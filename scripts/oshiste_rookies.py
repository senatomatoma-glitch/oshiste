#!/usr/bin/env python3
"""오시스테 🌟 이달의 신인 — 데뷔·신멤버·재시동 공연 자동 분류 → data/idol_rookies.json + rookies.html.

- 입력은 data/idol_planner_events.json 의 공개 이벤트(planner 레코드) · data/idol_teams.json(검증된 팀 프로필) ·
  data/team_videos.json(검증된 대표곡·신작 MV)뿐이다. 신규 수집·외부 요청 없음(크레딧 0).
- 분류는 **제목 근거만** 쓴다(추정 금지):
    ① 팀 데뷔 / 1st LIVE (`debut`)  — デビュー / Debut / プレデビュー / 初ライブ / 1st ONE-MAN / 1st LIVE /
                                     新グループ / 結成 / (일반)お披露目
    ② 신멤버 공개 / 재시동 (`member_restart`) — 新メンバーお披露目 / 新体制 / 再始動
       배지: 新メンバー → `new_member`(신멤버/新メンバー), 再始動 → `restart`(재시동/再始動)
  - 기존 팀의 기념·의상·투어 공개(周年·anniversary·新衣装·1st TOUR·新曲 등)는 뺀다.
  - 종료된 공연(end < today JST)은 뺀다.
  - 기간은 오늘 기준 이번 달 + 다음 달(자동 롤링). 시작 월이 그 두 달 안일 때만.
  - 같은 날짜·같은 팀·같은 회장이 여러 포털에서 들어오면 1장으로 병합한다.
- KO/JA 두 버전(data-ko/data-ja + assets/landing.js 토글). KO 칸에는 일본어 0건, JA 칸에는 한글 0건.
- 팀 사진·소개·멤버(사진·이름·개인 X)는 data/idol_teams.json 에 검증된 값(profile)이 있을 때만, 대표곡·신작 MV 은
  team_videos.json 에 있을 때만 표시한다. 멤버는 memberProfiles(사진·X) → 없으면 members/membersKo 텍스트만.
  값이 없는 팀·멤버는 지어내지 않고 그 블록 자체를 그리지 않는다.
- 상·하단에 공연·신인 홍보 PR 신청 배너(ads.html)를 둔다.

표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import calendar
import datetime
import html
import json
import os
import re
import sys
import unicodedata
from urllib.parse import quote

import oshiste_landing as landing
import oshiste_event_end

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JST = datetime.timezone(datetime.timedelta(hours=9))

BASE_URL = "https://oshiste.com/"
WEBSITE_ID = BASE_URL + "idol-stay.html#website"
PAGE_FILE = "rookies.html"
JSON_REL = os.path.join("data", "idol_rookies.json")
JSON_PATH = os.path.join(BASE, JSON_REL)
HTML_PATH = os.path.join(BASE, PAGE_FILE)
PLANNER_PATH = os.path.join(BASE, "data", "idol_planner_events.json")
TEAMS_PATH = os.path.join(BASE, "data", "idol_teams.json")
VIDEOS_PATH = os.path.join(BASE, "data", "team_videos.json")

OG_IMAGE = landing.OG_IMAGE
OG_ALT = landing.OG_ALT
SITE_NAME = landing.SITE_NAME
AUTHOR = landing.AUTHOR
GSC_TOKEN = landing.GSC_TOKEN
GA_ID = landing.GA_ID
SITE_DESC = landing.SITE_DESC

TITLE_KO = "오시스테 · 🌟 이달의 신인 — 데뷔·신멤버·재시동 공연"
TITLE_JA = "推しステ · 🌟 今月の新人 — デビュー・新メンバー・再始動公演"
DESC_KO = ("이번 달과 다음 달에 데뷔·신멤버 공개·재시동 무대를 갖는 아이돌 신인 그룹 공연을 "
           "공연 제목 근거로 분류해 모았어요. 회장·티켓 판매 일정·당일권 정보까지 한눈에 확인하세요.")
DESC_JA = ("今月・来月にデビュー・新メンバー発表・再始動のステージを迎える新人アイドルグループの公演を、"
           "公演タイトルの根拠だけで分類してまとめました。会場・チケット販売日程・当日券情報まで一目で確認できます。")
H1_EMOJI = "🌟"
H1_TEXT_KO = "이달의 신인"
H1_TEXT_JA = "今月の新人"
H1_KO = H1_EMOJI + " " + H1_TEXT_KO
H1_JA = H1_EMOJI + " " + H1_TEXT_JA

JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")

# --- 분류 규칙 (제목 근거만) ----------------------------------------------------
# 기존 팀의 기념·의상·투어 공개 — 신인 이벤트가 아니므로 먼저 제외한다.
_EXCLUDE_RE = re.compile(
    r"周年|anniversary|アニバーサリー|新衣装|衣装お披露目|新曲|新アルバム|ベストアルバム|"
    r"半年記念|全曲お披露目|"
    r"1st\s*(?:(?:ONE[\s\-–—]?MAN|LIVE)\s*)*TOUR|1st\s*One[\s\-–—]?Man\s*Tour|FIRST\s*TOUR|初ツアー",
    re.I,
)
# ② 신멤버 공개 / 재시동
_RESTART_RE = re.compile(r"新メンバーお披露目|新メンバー公開|新体制|再始動")
# ① 팀 데뷔 / 1st LIVE
_DEBUT_RE = re.compile(
    r"デビュー|Debut|DEBUT|プレデビュー|初ライブ|1st\s*ONE[\s\-–—]?MAN|1st\s*LIVE|新グループ|結成|お披露目",
    re.I,
)
_ANY_KW_RE = re.compile("|".join(p.pattern for p in (_RESTART_RE, _DEBUT_RE)), re.I)

# 비아이돌 신인 제외 (2026-12-27, 아카네 T-363 「제외 추천」) — 공식 음악이 LOUD 록 밴드로 확인된 팀.
# - Requiem HARU.: 전자·LOUD 록 밴드(공식 eggs.mu·YouTube). 12/30 DROP 공연 자체는 혼합 공연 가능성이 있어
#   남기고, 신인 목록(rookies.html·idol_rookies.json)에서만 뺀다.
# - ZIYOLA: LOUD 록 밴드(TuneCore·TicketDive). 1/29 DROP 공연은 chika 제외 규칙(idol_extra_sources)으로
#   통째로 빼고 신인 목록에서도 뺀다.
_NON_IDOL_ROOKIE_TEAM_NAMES = ("Requiem HARU.", "ZIYOLA")

# 팀 오추출 정정 — 제목에 우연히 들어간 팀 DB 이름(LOVE OVERFLOW→Overflow, アトリエパレット→미등록)은
# 공식 페이지(TicketDive 出演·공식 X)로 확인한 실제 팀명으로 바꾼다(2026-12-27).
_ROOKIE_TEAM_OVERRIDES = {
    "auto-shangrila-9867": "ウザ好き！",          # ウザ好き！ Debut LIVE 「LOVE OVERFLOW」 @下北沢シャングリラ
    "portal-tick-c3985a16da": "Atelier Palette",  # アトリエパレット デビューライブ (TicketDive 出演: Atelier Palette)
    "auto-clubdrop-57326": "AMUTA",               # 大阪お披露目無銭公演 -黎明- (アメリカ村 DROP 공식 스케줄 [ACT] AMUTA · WHITE LINE 공식)
}

# 신인 아님 — 이미 데뷔·활동 중인 팀의 원맨·생일·DVD 발매·정기공연 (2026-12-27 T-373 공식 확인 제외 추천 7건).
# 공식 근거를 직접 확인한 것만 넣는다(조건부·미확인 Lastmira portal-even-fef18c6327 는 넣지 않음).
#  · portal-tige-b1c846b2c0 モードラ — “モードラ1st LIVE DVD リリースPARTY” (1st LIVE DVD 발매 파티)
#    https://tiget.net/events/534612
#  · portal-tige-1cec9d498f first crush — “定期公演” 高咲める生誕祭&新春初ライブ (활동 중 팀의 정기공연)
#    https://tiget.net/events/545324
#  · portal-idol-dd2cca306e MELYUME — 공식 사이트 “2026年1月10日 デビュー” (1/4 는 1st ONEMAN)
#    https://www.melyume.jp/ · https://livepocket.jp/e/melyume_1stoneman
#  · portal-tige-160c16b86e 桜伊りい子 — “桜伊りい子生誕祭＆ソロデビュー” (그룹 'らん' 오추출)
#    https://tiget.net/events/547413
#  · portal-idol-351fa87a75 Prism☆Prince — 2026-11 이전부터 활동(GIGGS 23건·11/28·12/19 등), 12/29 1st ONE MAN
#    https://giggs.eggs.mu/artist/7314bf3238fd11f180340a · https://ticketdive.com/event/PrismPrince1229
#  · portal-tick-ad6860ffd7 Gimme!×Gimme! — 소속사 공식 “4月12日プレデビュー” (1/13 1st ONEMAN)
#    https://mec-ent.com/artist/
#  · portal-live-3f57f8a0ac Dr.CUTTER — 소속사 공식 “2026年7月6日デビュー” (1/12 1st ワンマン)
#    https://www.tearrabbits.com/ · https://livepocket.jp/e/t2fo1
_ESTABLISHED_ROOKIE_EVENT_IDS = frozenset({
    "portal-tige-b1c846b2c0",
    "portal-tige-1cec9d498f",
    "portal-idol-dd2cca306e",
    "portal-tige-160c16b86e",
    "portal-idol-351fa87a75",
    "portal-tick-ad6860ffd7",
    "portal-live-3f57f8a0ac",
})
# 2026-12-31 잔여 QA — 「이달의 신인」에서 뺀 공연 2건(공식 출처 재확인).
#  · portal-live-0d5defb29d: G.O.A.T. 1st ONE-MAN LIVE (2027-01-13 ESAKA MUSE) — 공식 YouTube(@20-G.O.A.T-03)·LivePocket
#    (https://livepocket.jp/e/20goat03) 어디에도 아이돌·デビュー 표기가 없고 'Performer/Artist' + '1st ONE-MAN LIVE'(첫 단독 라이브)만 있다.
#    2026년에도 이벤트 출연을 이어온 4인 퍼포머 그룹(멤버 Riku·S.SORA·TOMOKI 는 PRODUCE 101 JAPAN 新世界 출신 · 島原晃介는 댄서/엔터테이너)
#    → 아이돌 데뷔 공연으로 확정할 수 없어 신인 목록에서 뺀다(추정 금지). 팀·공연은 일반 일정에 유지.
#  · portal-even-fef18c6327: 『Lastmiraデビューライブ打ち上げ！』(2027-01-17 ROCK CAFE LOFT) — 공식 X @lalalamimimi00 2026-12-27
#    “デビューライブ裏話などお喋り” 토크 뒤풀이. 데뷔 라이브는 1/16 portal-even-775f204168 하나만 남긴다.
_EXCLUDED_ROOKIE_EVENT_IDS = frozenset({
    "portal-live-0d5defb29d",
    "portal-even-fef18c6327",
})
# 같은 팀의 다른 공연이 다시 수집돼도 신인 목록에 안 붙게 (정확 일치 team_key만 — 2글자 'らん' 같은 부분문자열 검색은 하지 않는다).
# _norm 이 아래에 정의되므로 값 계산은 _NON_IDOL_ROOKIE_KEYS 옆에서 한다.

# 구분 배지 (KO / JA)
BADGES = {
    "debut": ("데뷔", "デビュー"),
    "new_member": ("신멤버", "新メンバー"),
    "restart": ("재시동", "再始動"),
}
KIND_LABELS = {
    "debut": ("데뷔", "デビュー"),
    "member_restart": ("신멤버·재시동", "新メンバー・再始動"),
}

# 지역 탭 (2026-12-27 세나님 지시 → 2026-12-28 확장) — 신인 목록을 전체 · 도쿄 · 오사카 · 나고야 · 후쿠오카 · 그 외로 나눈다.
#   data-region-group = tokyo · osaka · nagoya · fukuoka ·
#   other(그 밖의 모든 지역: 고베·한국 등)
#   planner region 이 'other' 로만 적혀 있어도 회장·제목에 나고야/후쿠오카 단서가 있으면 그 지역으로 묶는다.
REGION_GROUPS = (
    ("tokyo", "도쿄", "東京"),
    ("osaka", "오사카", "大阪"),
    ("nagoya", "나고야", "名古屋"),
    ("fukuoka", "후쿠오카", "福岡"),
    ("other", "그 외", "その他"),
)

_NAGOYA_HINT_RE = re.compile(r"名古屋|ナゴヤ|今池|大須|金山|愛知|バンテリン|IGアリーナ|日本ガイシ|ガイシホール|나고야|nagoya", re.I)
_FUKUOKA_HINT_RE = re.compile(r"福岡|博多|天神|唐人町|みずほPayPay|PayPayドーム|マリンメッセ|후쿠오카|fukuoka", re.I)


def region_group(region, *hints) -> str:
    """planner region(+회장·제목 단서) → 카드 data-region-group ('tokyo' | 'osaka' | 'nagoya' | 'fukuoka' | 'other')."""
    r = str(region or "").strip().lower()
    if r in ("tokyo", "osaka", "nagoya", "fukuoka"):
        return r
    text = " ".join(str(h or "") for h in hints)
    if text:
        if _NAGOYA_HINT_RE.search(text):
            return "nagoya"
        if _FUKUOKA_HINT_RE.search(text):
            return "fukuoka"
    return "other"


def event_region_group(ev: dict) -> str:
    """신인 이벤트(또는 planner 레코드)의 지역 그룹 — region 이 'other' 여도 회장·제목 단서로 나고야·후쿠오카를 구분한다."""
    return region_group(ev.get("region"), ev.get("venueJa"), ev.get("venueKo"), ev.get("titleJa"), ev.get("artistJa"))


def event_region(ev: dict) -> str:
    """planner 레코드의 공연 지역 — region 이 비어 있으면 공연 지역 정규화 기준으로 채운다.

    planner region 은 sync_idol_stay.classify_region 이 회장·제목 텍스트로 정규화한 값이다.
    값이 비어 있는 레코드는 'other' 로 몰지 않고 같은 기준(classify_region)으로 다시 분류한다.
    """
    region = str(ev.get("region") or "").strip().lower()
    if region:
        return region
    text = " ".join(str(ev.get(k) or "") for k in ("venueJa", "venueKo", "artistJa", "artistKo"))
    try:
        import sync_idol_stay as idol  # sync_idol_stay 가 이 모듈을 import 하므로 런타임 import
        return str(idol.classify_region(text) or "other").strip().lower()
    except Exception:  # noqa: BLE001 - 기준 모듈을 못 읽어도 페이지 생성은 계속
        return "other"

_SALE_KIND_LABELS = {"lottery": ("추첨", "抽選"), "first": ("선착", "先着"),
                     "general": ("일반", "一般"), "other": ("판매", "販売")}
_SALE_STATUS_LABELS = {"open": ("판매 중", "受付中"), "upcoming": ("예정", "開始前"),
                       "closed": ("마감", "終了")}
_WALKIN_LABELS = {"ok": ("당일권 가능", "当日券あり"), "ng": ("당일권 없음", "当日券なし")}

_VIDEO_LIVE_KINDS = ("official_live", "official_live_mv")


# --------------------------------------------------------------------------- 기본 유틸

def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def pa(ko, ja) -> str:
    return 'data-ko="%s" data-ja="%s"' % (esc(ko), esc(ja))


def _norm(text: str) -> str:
    """팀·회장 비교용: NFKC 소문자, 문자·숫자(가나·한자·한글 포함)만 남긴다."""
    s = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


_NON_IDOL_ROOKIE_KEYS = {_norm(n) for n in _NON_IDOL_ROOKIE_TEAM_NAMES}
# 신인 아님 팀 키 — _norm 이 아래에 정의되므로 여기서 계산한다.
_ESTABLISHED_ROOKIE_TEAM_KEYS = {_norm(n) for n in (
    "モードラ", "first crush", "MELYUME", "Prism☆Prince", "Gimme!×Gimme!", "Dr.CUTTER")}


def _http_url(value) -> str:
    u = str(value or "").strip()
    return u if u.startswith(("https://", "http://")) else ""


# 개인 X 프로필만 카드에 건다(https·x.com/twitter.com 경로만 통과).
_X_URL_RE = re.compile(r"^https://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_.\-]+(?:[/?#]\S*)?$", re.I)

# X(구 Twitter) 버튼 글리프 — U+1D54F(𝕏) 문자는 폰트에 따라 ☒로 깨져 보여서
# team-card.js SNS_ICON_SVG.x 와 같은 인라인 SVG 경로를 쓴다.
_X_ICON_SVG = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">'
               '<path fill="currentColor" d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817'
               'L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/>'
               '</svg>')


def _asset_or_url(value, base_dir: str) -> str:
    """검증된 사진 경로 — assets/ 로컬 파일이 실제로 있을 때만, 또는 https URL."""
    u = str(value or "").strip()
    if u.startswith(("https://", "http://")):
        return u
    if u.startswith("assets/") and os.path.isfile(os.path.join(base_dir, u)):
        return u
    return ""


def member_list(row: dict, base_dir: str = BASE) -> list:
    """검증된 멤버 목록 — memberProfiles(사진·X) 우선, 없으면 members(+membersKo) 이름만.

    돌려주는 각 항목: {"name"(JA), "nameKo"(KO), "photo"?, "xUrl"?}. 확인된 값만 남기고 추측으로 채우지 않는다.
    """
    out = []
    profs = row.get("memberProfiles")
    if isinstance(profs, list):
        for m in profs:
            if not isinstance(m, dict):
                continue
            name = str(m.get("name") or "").strip()
            name_ko = str(m.get("nameKo") or "").strip()
            if not name and not name_ko:
                continue
            item = {}
            if name:
                item["name"] = name
            if name_ko:
                item["nameKo"] = name_ko
            photo = _asset_or_url(m.get("photo"), base_dir)
            if photo:
                item["photo"] = photo
            x_url = _http_url(m.get("xUrl"))
            if x_url and _X_URL_RE.match(x_url):
                item["xUrl"] = x_url
            out.append(item)
    if out:
        return out
    mem = row.get("members")
    if isinstance(mem, list):
        ko_list = row.get("membersKo") if isinstance(row.get("membersKo"), list) else []
        for i, m in enumerate(mem):
            name = str(m if isinstance(m, str) else "").strip()
            if not name:
                continue
            item = {"name": name}
            ko = str(ko_list[i]).strip() if i < len(ko_list) and isinstance(ko_list[i], str) else ""
            if ko:
                item["nameKo"] = ko
            out.append(item)
    return out


# --------------------------------------------------------------------------- 기간 창

def window_months(today: datetime.date):
    """오늘 기준 이번 달·다음 달 → (["YYYY-MM", "YYYY-MM"], 시작일, 종료일)."""
    y, m = today.year, today.month
    first_key = "%04d-%02d" % (y, m)
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    next_key = "%04d-%02d" % (ny, nm)
    from_date = datetime.date(y, m, 1)
    to_date = datetime.date(ny, nm, calendar.monthrange(ny, nm)[1])
    return [first_key, next_key], from_date, to_date


def month_key_label(key: str):
    """'2026-12' → ('2026.12', '2026年12月')."""
    y, m = int(key[:4]), int(key[5:7])
    return "%d.%d" % (y, m), "%d年%d月" % (y, m)


# --------------------------------------------------------------------------- 분류 · 팀 · 중복

def classify_title(title: str):
    """제목 → {"kind", "badge", "keyword"} 또는 None. 기념·의상·투어 공개는 먼저 제외."""
    t = str(title or "").strip()
    if not t or _EXCLUDE_RE.search(t):
        return None
    m = _RESTART_RE.search(t)
    if m:
        kw = m.group(0)
        badge = "restart" if "再始動" in kw else "new_member"
        return {"kind": "member_restart", "badge": badge, "keyword": kw}
    m = _DEBUT_RE.search(t)
    if m:
        return {"kind": "debut", "badge": "debut", "keyword": m.group(0)}
    return None


def team_index(teams_doc):
    """(teams_by_key, name_pairs) — teams_by_key: 정규화 이름 → row, name_pairs: 긴 이름부터."""
    by_key, pairs = {}, {}
    for row in ((teams_doc or {}).get("teams") or []):
        if not isinstance(row, dict):
            continue
        nm = str(row.get("name") or "").strip()
        key = _norm(nm)
        if not key:
            continue
        by_key.setdefault(key, row)
        pairs[key] = (key, nm)
        ko = str(row.get("nameKo") or "").strip()
        kko = _norm(ko)
        if kko and kko not in pairs:
            pairs[kko] = (key, nm)
        # 별칭(aliases)은 프로필 조회용으로만 — 제목 스캔(pairs)은 그대로 두어 기존 추출 결과를 바꾸지 않는다.
        for alias in (row.get("aliases") or []):
            ak = _norm(str(alias or ""))
            if ak:
                by_key.setdefault(ak, row)
    ordered = sorted(pairs.items(), key=lambda kv: (-len(kv[0]), kv[0]))
    return by_key, ordered


def extract_team(title: str, pairs):
    """제목에서 팀을 찾는다 — 팀 DB 이름 일치 우선(긴 것부터, 먼저 나오는 것), 없으면 키워드 앞 토큰."""
    t = str(title or "")
    tn = _norm(t)
    best = None
    for norm_name, (key, nm) in pairs:
        if len(norm_name) < 2:
            continue
        idx = tn.find(norm_name)
        if idx < 0:
            continue
        # 긴 이름 우선 — 짧은 ASCII 팀명(HE 등)이 다른 단어('THE') 안에서 먼저 걸리는 오탐을 막는다.
        cand = (-len(norm_name), idx, key, nm)
        if best is None or cand < best:
            best = cand
    if best:
        return best[3], best[2]
    # 폴백: 첫 분류 키워드 앞 토큰 (예: 'G.O.A.T. 1st ONE-MAN LIVE' → G.O.A.T. · '【大阪公演】ケセラブルー …' → ケセラブルー)
    m = _ANY_KW_RE.search(t)
    prefix = t[:m.start()] if m else t
    prefix = re.sub(r"^\s*【[^】]{1,24}】\s*", "", prefix)
    prefix = re.sub(r"^\s*[『「（(\[]\s*", "", prefix).strip()
    prefix = re.sub(r"[\s\-–—~〜・:：/]+$", "", prefix)
    parts = prefix.split()
    token = parts[0] if parts else prefix
    token = token.strip("『』「」【】[]()（）<>《》")
    return token, _norm(token)


def _same_venue(a: str, b: str) -> bool:
    """같은 회장으로 볼지 — 정규화 문자열이 같거나, 한쪽이 다른 쪽을 포함(4자 이상)."""
    ka, kb = _norm(a), _norm(b)
    if not ka or not kb:
        return ka == kb
    if ka == kb:
        return True
    short, long_ = (ka, kb) if len(ka) <= len(kb) else (kb, ka)
    return len(short) >= 4 and short in long_


def _rec_score(rec: dict):
    """병합 대표 선정 — 정보가 많은 쪽(티켓 판매 일정·티켓 링크·시간·상세·가격)."""
    timed = bool(str(rec.get("timeKo") or "").strip()) and "확인" not in str(rec.get("timeKo") or "")
    return (
        1 if rec.get("ticketSales") else 0,
        1 if rec.get("ticketUrl") else 0,
        1 if timed else 0,
        1 if rec.get("detailUrl") else 0,
        1 if rec.get("priceJpy") is not None else 0,
    )


_FILL_FIELDS = ("ticketSales", "ticketUrl", "detailUrl", "map", "walkIn", "walkInNoteKo", "walkInNoteJa",
                "timeKo", "timeJa", "t0", "t1", "priceJpy", "validFrom", "saleStart", "saleEnd",
                "region")


def dedupe_rookies(records: list):
    """같은 날짜 · 같은 팀 · 같은 회장 → 1건으로 병합(정보 많은 레코드 우선, 빈 칸은 다른 포털 값으로 보충)."""
    groups = []  # list of list[dict]
    for rec in records:
        placed = None
        for g in groups:
            head = g[0]
            if (head.get("start") == rec.get("start") and head.get("end") == rec.get("end")
                    and head.get("teamKey") == rec.get("teamKey")
                    and _same_venue(head.get("venueJa") or "", rec.get("venueJa") or "")):
                placed = g
                break
        if placed is None:
            groups.append([rec])
        else:
            placed.append(rec)
    merged = []
    for g in groups:
        order = sorted(g, key=lambda r: (tuple(-x for x in _rec_score(r)), str(r.get("id") or "")))
        primary = dict(order[0])
        for other in order[1:]:
            for k in _FILL_FIELDS:
                if primary.get(k) in (None, "", [], {}):
                    if other.get(k) not in (None, "", [], {}):
                        primary[k] = other[k]
        primary["mergedIds"] = sorted(str(r.get("id") or "") for r in g)
        merged.append(primary)
    merged.sort(key=lambda r: (str(r.get("start") or ""), str(r.get("t0") or "99:99"),
                               str(r.get("teamKey") or ""), str(r.get("id") or "")))
    return merged


def _clean_sales(sales):
    out = []
    for s in sales or []:
        if not isinstance(s, dict):
            continue
        kind = str(s.get("kind") or "other")
        fb_ko, fb_ja = _SALE_KIND_LABELS.get(kind, _SALE_KIND_LABELS["other"])
        lko = str(s.get("labelKo") or "").strip()
        lja = str(s.get("labelJa") or "").strip()
        if not lko or not lja or JA_RE.search(lko) or HANGUL_RE.search(lja):
            lko, lja = fb_ko, fb_ja
        row = {"labelKo": lko, "labelJa": lja, "kind": kind,
               "start": str(s.get("start") or ""), "end": str(s.get("end") or ""),
               "status": str(s.get("status") or "")}
        out.append(row)
    return out


def _sale_dt(value: str) -> str:
    """'2027-01-16T15:30+09:00' → '2027/1/16 15:30' (시각 없으면 날짜만)."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    day, _, rest = raw.partition("T")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
        return ""
    d = datetime.date.fromisoformat(day)
    txt = "%d/%d/%d" % (d.year, d.month, d.day)
    hm = re.match(r"^(\d{2}):(\d{2})", rest)
    if hm:
        txt += " %s:%s" % (hm.group(1), hm.group(2))
    return txt


def collect_rookies(planner_events, today: datetime.date, teams_doc, videos_doc, base_dir: str = BASE,
                    now: datetime.datetime = None):
    """planner 이벤트 → (doc, events). doc 은 data/idol_rookies.json 으로 저장할 공개 문서.

    2027-01-01 P1 — now 를 주면 날짜가 아니라 실제 종료 시각(oshiste_event_end.ended_by_now)이 지난 공연을 뺸다.
    """
    months, win_from, win_to = window_months(today)
    month_set = set(months)
    today_iso = today.isoformat()
    from_iso, to_iso = win_from.isoformat(), win_to.isoformat()

    by_key, pairs = team_index(teams_doc)
    videos = {}
    for v in ((videos_doc or {}).get("teams") or []):
        if not isinstance(v, dict):
            continue
        key = str(v.get("teamKey") or "").strip()
        url = _http_url(v.get("url"))
        if not key or not url or v.get("verified") is not True or key in videos:
            continue
        if "youtube.com" not in url and "youtu.be" not in url:
            continue
        videos[key] = {"url": url, "videoKind": str(v.get("videoKind") or ""),
                       "title": str(v.get("title") or "")}

    candidates = []
    for ev in planner_events or []:
        if not isinstance(ev, dict):
            continue
        title_ja = str(ev.get("artistJa") or "").strip()
        title_ko = str(ev.get("artistKo") or "").strip()
        cls = classify_title(title_ja or title_ko)
        if not cls:
            continue
        start = str(ev.get("start") or "")[:10]
        end = str(ev.get("end") or start)[:10]
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", start) or not re.match(r"^\d{4}-\d{2}-\d{2}$", end):
            continue
        if (oshiste_event_end.ended_by_now(ev, now) if now is not None
                else oshiste_event_end.ended_before_day(ev, today)):  # 끝난 공연 제외(실제 종료 시각 기준)
            continue
        if start > to_iso or end < from_iso:     # 이번 달~다음 달 밖 제외
            continue
        month = start[:7]
        if month not in month_set:
            continue
        team_name, team_key = extract_team(title_ja or title_ko, pairs)
        _ov = _ROOKIE_TEAM_OVERRIDES.get(str(ev.get("id") or ""))
        if _ov:
            team_name, team_key = _ov, _norm(_ov)
        if not str(team_name or "").strip() or not str(team_key or "").strip():
            # 제목만으로 팀을 찾지 못하는 공연(예: '新体制お披露目公演' — 日暮里ネコシアター)은
            # 어느 신인 그룹인지 알 수 없어 신인 목록에서 뺀다(팀 필터 링크도 만들 수 없다).
            continue
        _trow = by_key.get(team_key)
        if isinstance(_trow, dict) and (_trow.get("excludeFromPromotion") is True or _trow.get("excludeFromRanking") is True):
            continue                          # 랭킹·홍보 제외 팀(excludeFromPromotion·excludeFromRanking) — 신인 홍보 목록에서도 뺀다
        if (team_key in _NON_IDOL_ROOKIE_KEYS or _norm(team_name) in _NON_IDOL_ROOKIE_KEYS
                or any(k in _norm(title_ja or title_ko) for k in _NON_IDOL_ROOKIE_KEYS)):
            continue                          # 비아이돌 밴드(Requiem HARU.·ZIYOLA) — 신인 목록 제외
        if (str(ev.get("id") or "") in _ESTABLISHED_ROOKIE_EVENT_IDS or str(ev.get("id") or "") in _EXCLUDED_ROOKIE_EVENT_IDS
                or team_key in _ESTABLISHED_ROOKIE_TEAM_KEYS or _norm(team_name) in _ESTABLISHED_ROOKIE_TEAM_KEYS):
            continue                          # 이미 데뷔·활동 중인 팀의 원맨·정기공연·DVD 발매 · 아이돌 데뷔 근거 없는 공연·뒤풀이 — 신인 목록 제외(T-373·2026-12-31)
        rec = {
            "id": str(ev.get("id") or ""),
            "kind": cls["kind"],
            "badge": cls["badge"],
            "keyword": cls["keyword"],
            "titleKo": title_ko or title_ja,
            "titleJa": title_ja or title_ko,
            "team": team_name,
            "teamKey": team_key,
            "start": start,
            "end": end,
            "month": month,
            "region": event_region(ev),
            "timeKo": str(ev.get("timeKo") or ""),
            "timeJa": str(ev.get("timeJa") or ev.get("timeKo") or ""),
            "t0": str(ev.get("t0") or ""),
            "venueKo": str(ev.get("venueKo") or ""),
            "venueJa": str(ev.get("venueJa") or ev.get("venueKo") or ""),
        }
        mp = str(ev.get("map") or "")
        if mp.startswith("https://"):
            rec["map"] = mp
        for key in ("detailUrl", "ticketUrl"):
            u = _http_url(ev.get(key))
            if u:
                rec[key] = u
        sales = _clean_sales(ev.get("ticketSales"))
        if sales:
            rec["ticketSales"] = sales
        walk = str(ev.get("walkIn") or "unknown").strip().lower()
        rec["walkIn"] = walk if walk in ("ok", "ng") else "unknown"
        if rec["walkIn"] in ("ok", "ng"):
            nko, nja = str(ev.get("walkInNoteKo") or "").strip(), str(ev.get("walkInNoteJa") or "").strip()
            if nko and nja and not JA_RE.search(nko) and not HANGUL_RE.search(nja):
                rec["walkInNoteKo"], rec["walkInNoteJa"] = nko, nja
        if isinstance(ev.get("priceJpy"), int) and not isinstance(ev.get("priceJpy"), bool) and ev.get("priceJpy") > 0:
            rec["priceJpy"] = ev["priceJpy"]
        for key in ("validFrom", "saleStart", "saleEnd"):
            if ev.get(key):
                rec[key] = str(ev.get(key))
        candidates.append(rec)

    events = dedupe_rookies(candidates)

    for rec in events:
        row = by_key.get(rec.get("teamKey")) or {}
        profile = {}
        photo = _asset_or_url(row.get("photo"), base_dir)
        if photo:
            profile["photo"] = photo
        # 팀 소개는 있는 언어 쪽만 — KO 칸엔 일본어 0건, JA 칸엔 한글 0건.
        bio_ko = str(row.get("bio") or "").strip()
        bio_ja = str(row.get("bioJa") or "").strip()
        if bio_ko and JA_RE.search(bio_ko):
            bio_ko = ""
        if bio_ja and HANGUL_RE.search(bio_ja):
            bio_ja = ""
        if bio_ko:
            profile["bioKo"] = bio_ko
        if bio_ja:
            profile["bioJa"] = bio_ja
        # 팀 공식 X — 팀 프로필 links.x 에 공식 확인된 값이 있을 때만.
        _links = row.get("links") if isinstance(row.get("links"), dict) else {}
        _team_x = _http_url(_links.get("x"))
        if _team_x and _X_URL_RE.match(_team_x):
            profile["xUrl"] = _team_x
        members = member_list(row, base_dir)
        if members:
            profile["members"] = members
        if profile:
            rec["teamProfile"] = profile
        vid = videos.get(rec.get("teamKey"))
        if vid:
            rec["video"] = dict(vid)

    by_month = {m: sum(1 for e in events if e["month"] == m) for m in months}
    by_region = {key: 0 for key, _, _ in REGION_GROUPS}
    for e in events:
        by_region[event_region_group(e)] += 1
    doc = {
        "schema": 1,
        "generatedAt": "",
        "today": today_iso,
        "note": ("이달의 신인 — 이번 달·다음 달 공연 제목의 데뷔·신멤버·재시동 키워드로만 분류(추정 금지). "
                 "기존 팀의 기념일·신의상·1st TOUR 공개는 제외하고, 끝난 공연은 뺀다. "
                 "같은 날짜·팀·회장의 여러 포털 기록은 1건으로 병합."),
        "window": {"months": months, "from": from_iso, "to": to_iso},
        "counts": {
            "total": len(events),
            "debut": sum(1 for e in events if e["kind"] == "debut"),
            "member_restart": sum(1 for e in events if e["kind"] == "member_restart"),
            "new_member": sum(1 for e in events if e["badge"] == "new_member"),
            "restart": sum(1 for e in events if e["badge"] == "restart"),
            "byMonth": by_month,
            "byRegion": by_region,
        },
        "events": events,
    }
    return doc, events


# --------------------------------------------------------------------------- HTML

_RK_STYLE = """
    /* 🌟 이달의 신인 전용 — 랜딩 공용 토큰/헤더/푸터(landing.css) 위에 카드만 얹는다 */
    /* 🌟 이모지 분리 — landing.css 의 .hero h1 그라데이션(background-clip: text · color: transparent)이
       이모지까지 덮어 검게 뭉개지는 것을 막고 원래 컬러 별 이모지로 그린다 */
    .hero h1 .hero-emoji {
      display: inline-block; margin-right: 0.1em;
      background: none; -webkit-background-clip: border-box; background-clip: border-box;
      -webkit-text-fill-color: initial; color: initial;
      font-family: "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif;
    }
    /* 공연·신인 홍보 PR 신청 배너 — idol-stay 템플릿과 같은 모양 */
    .pr-banner {
      display: flex; flex-wrap: wrap; align-items: center; gap: 5px 9px;
      min-height: 44px;
      margin: 10px 0 2px; padding: 9px 12px; border-radius: 14px;
      border: 1.5px dashed #f2789b;
      background: linear-gradient(120deg, #fff1f6 0%, #fffaf0 55%, #fff6e9 100%);
      color: #4a3f44; text-decoration: none;
      box-shadow: 0 3px 10px rgba(242, 120, 155, 0.12); line-height: 1.35;
    }
    .pr-badge {
      flex: 0 0 auto; font-size: 10.5px; font-weight: 800; letter-spacing: 0.03em;
      color: #fff; background: linear-gradient(135deg, #f2789b 0%, #ff9a6b 100%);
      border-radius: 999px; padding: 3px 8px; white-space: nowrap;
    }
    .pr-title {
      flex: 1 1 200px; min-width: 0; font-size: 12.8px; font-weight: 800;
      color: #4a3f44; word-break: keep-all; overflow-wrap: anywhere;
    }
    .pr-cta { flex: 0 0 auto; margin-left: auto; font-size: 12px; font-weight: 800; color: #c2185b; white-space: nowrap; }
    @media (max-width: 599.98px) {
      /* 모바일: 윗줄에 PR 배지(좌) + 신청하기(우), 아랫줄에 안내 문구를 전체 폭으로 — idol-stay 템플릿과 같은 2단 배치 */
      .pr-banner { padding: 12px 14px; gap: 8px 10px; border-radius: 14px; margin: 12px 0 14px; }
      .pr-badge { order: 1; font-size: 11px; padding: 4px 10px; }
      .pr-cta { order: 2; margin-left: auto; font-size: 12.5px; padding: 3px 11px; border-radius: 999px; border: 1.5px solid #f2789b; background: #fff; }
      .pr-title { order: 3; flex: 1 1 100%; font-size: 13px; line-height: 1.45; }
    }
    .rk-stats { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    /* 필터 3줄 — 줄마다 왼쪽에 라벨(지역/월/유형)을 둔다. 칩은 위→아래 단계별(cascade) 건수 */
    .rk-controls { display: flex; flex-direction: column; align-items: stretch; gap: 6px; margin: 2px 0 10px; }
    .rk-row { display: flex; align-items: flex-start; gap: 6px; }
    .rk-row-label {
      flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center;
      min-width: 40px; height: 24px; margin-top: 10px; padding: 0 8px; border-radius: 999px;
      background: var(--bg-soft); color: var(--muted); font-size: 11px; font-weight: 800;
      line-height: 1; letter-spacing: 0.02em; white-space: nowrap;
    }
    .rk-regions, .rk-tabs, .rk-kinds { display: flex; flex-wrap: wrap; gap: 6px; flex: 1 1 auto; min-width: 0; }
    .rk-tab, .rk-kind, .rk-region {
      display: inline-flex; align-items: center; min-height: 34px; padding: 0 14px;
      border-radius: 999px; border: 1.5px solid var(--line); background: #fff; color: var(--ink);
      font-family: var(--font-body); font-size: 12px; font-weight: 800; line-height: 1.2; cursor: pointer;
      white-space: nowrap;
    }
    .rk-tab.on, .rk-kind.on, .rk-region.on { border-color: var(--accent); background: var(--pink-soft); color: var(--accent-strong); }
    /* 0건 칩은 흐리게 — pointer-events·disabled 없이 클릭(선택·해제)은 그대로 가능 */
    .rk-tab.zero, .rk-kind.zero, .rk-region.zero { opacity: 0.45; }
    /* 모바일(≤700px) — 칩 여백·글자를 줄여 月·タイプ 3칩이 390px 폭에서도 한 줄에 들어가게 한다 */
    @media (max-width: 699.98px) {
      .rk-row { gap: 3px; }
      .rk-row-label { min-width: 30px; height: 22px; margin-top: 11px; padding: 0 4px; font-size: 10.5px; letter-spacing: 0; }
      .rk-regions, .rk-tabs, .rk-kinds { gap: 2px; }
      .rk-tab, .rk-kind, .rk-region { padding: 0 4px; font-size: 10.5px; letter-spacing: 0; }
    }
    /* 좁은 휴대폰(≤460px) — 지역 6칩은 3×2 같은 폭 그리드로 정렬 */
    @media (max-width: 459.98px) {
      .rk-regions { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px; }
      .rk-regions .rk-region { justify-content: center; padding: 0 4px; }
    }
    /* 375~389px 기기에서도 月·タイプ 3칩이 한 줄에 있도록 한 단계 더 조인 규칙 */
    @media (max-width: 389.98px) {
      .rk-row-label { min-width: 30px; padding: 0 3px; }
      .rk-tab, .rk-kind, .rk-region { padding: 0 4px; font-size: 10px; }
    }
    .rk-result { margin: 0 0 10px; font-size: 12px; font-weight: 700; color: var(--muted); line-height: 1.4; }
    .rk-result:empty { display: none; }
    .rk-list { display: grid; gap: 12px; margin: 0 0 14px; }
    .rk-card {
      background: var(--bg-elev); border: 1.5px solid var(--line); border-radius: 18px;
      padding: 12px 14px; box-shadow: var(--shadow-sm); min-width: 0;
    }
    .rk-head { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin-bottom: 8px; }
    .rk-badge {
      display: inline-flex; align-items: center; border-radius: 999px; padding: 3px 10px;
      font-size: 11px; font-weight: 800; line-height: 1.2; color: #fff; white-space: nowrap;
    }
    .rk-badge.debut { background: linear-gradient(135deg, #f2789b 0%, #ff9a6b 100%); }
    .rk-badge.new_member { background: linear-gradient(135deg, #4e9c86 0%, #68c3a8 100%); }
    .rk-badge.restart { background: linear-gradient(135deg, #7a6bb5 0%, #a58bd6 100%); }
    .rk-date { font-family: var(--font-mono); font-size: 12.5px; font-weight: 700; color: var(--accent-strong); }
    .rk-dday {
      font-family: var(--font-mono); font-size: 11px; font-weight: 700; color: var(--mint-strong);
      background: var(--mint-soft); border: 1px solid var(--mint); border-radius: 999px; padding: 2px 8px;
    }
    .rk-body { display: flex; gap: 12px; align-items: flex-start; }
    .rk-thumb { flex: 0 0 76px; width: 76px; height: 76px; border-radius: 14px; overflow: hidden; background: var(--bg-soft); border: 1px solid var(--line); }
    .rk-thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .rk-main { flex: 1 1 auto; min-width: 0; }
    /* 제목 줄바꿈 — keep-all 로 낱말 안 줄바꿈을 막고, break-word 로 줄이 넘칠 때만 낱말을 깬다.
       (anywhere 는 `DEBUT LIVE!` 의 끝 `!` 한 글자를 다음 줄로 떨어뜨려서 쓰지 않는다) */
    .rk-title { margin: 0 0 4px; font-family: var(--font-display); font-size: 16px; line-height: 1.35; color: var(--ink); word-break: keep-all; overflow-wrap: break-word; }
    .rk-bio { margin: 0 0 6px; font-size: 12px; color: var(--muted); line-height: 1.5; }
    .rk-bio:empty { display: none; }
    /* 👥 멤버 — 검증된 사진·이름·개인 X 가 있을 때만 그린다(없으면 이 블록 자체가 없다) */
    .rk-members { margin: 10px 0 0; padding: 9px 10px 10px; border-radius: 14px; border: 1px solid var(--line); background: #FFF9FB; min-width: 0; }
    .rk-mem-head { display: flex; align-items: center; gap: 6px; margin: 0 0 8px; }
    .rk-mem-title { font-size: 12px; font-weight: 800; color: var(--ink); line-height: 1.2; }
    .rk-mem-count {
      display: inline-flex; align-items: center; padding: 1px 8px; border-radius: 999px;
      background: var(--pink-soft); color: var(--accent-strong); font-size: 10.5px; font-weight: 800;
      line-height: 1.5; white-space: nowrap;
    }
    .rk-mem-grid { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; justify-content: center; gap: 8px 4px; }
    .rk-mem {
      flex: 0 0 calc((100% - 12px) / 4); max-width: 84px; min-width: 0;
      display: flex; flex-direction: column; align-items: center; gap: 3px; text-align: center;
    }
    .rk-mem-ava {
      position: relative; width: 52px; height: 52px; border-radius: 50%; overflow: hidden;
      border: 2px solid #fff; background: linear-gradient(135deg, #FFE6EE 0%, #F7C8DA 100%);
      box-shadow: 0 2px 7px rgba(120, 50, 78, 0.14);
      display: flex; align-items: center; justify-content: center; flex: 0 0 auto;
    }
    .rk-mem-ava img { width: 100%; height: 100%; object-fit: cover; display: block; }
    .rk-mem-ini { display: none; align-items: center; justify-content: center; width: 100%; height: 100%; color: var(--accent-strong); font-size: 16px; font-weight: 800; }
    .rk-mem-ava.rk-mem-noimg img { display: none; }
    .rk-mem-ava.rk-mem-noimg .rk-mem-ini { display: flex; }
    .rk-mem-name { max-width: 100%; font-size: 10.5px; font-weight: 700; color: var(--ink); line-height: 1.3; overflow-wrap: anywhere; }
    .rk-mem-x {
      display: inline-flex; align-items: center; justify-content: center; min-width: 44px; min-height: 44px; padding: 0 6px;
      border: 1px solid #EADCE2; border-radius: 999px; background: #fff; color: #111; font-size: 12px; font-weight: 800;
      line-height: 1; text-decoration: none;
    }
    .rk-mem-x svg { width: 15px; height: 15px; display: block; }
    .rk-mem-x:hover, .rk-mem-x:focus-visible { border-color: var(--accent); background: var(--pink-soft); color: var(--accent-strong); outline: none; }
    .rk-mem-x:active { transform: scale(0.95); }
    .rk-mem-chips { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: 5px; }
    .rk-mem-chip {
      display: inline-flex; align-items: center; padding: 3px 10px; border-radius: 999px; border: 1px solid var(--line);
      background: #fff; font-size: 11.5px; font-weight: 700; color: var(--ink); line-height: 1.3;
    }
    /* 회장·시간·지도 — 카드마다 배치가 달라지지 않게 회장은 자기 줄, 아래 보조 줄에 시간(왼쪽)·지도 칩(오른쪽)을 고정한다 */
    .rk-meta { display: flex; flex-direction: column; align-items: stretch; gap: 5px; font-size: 12px; color: var(--ink); }
    .rk-venue { font-weight: 800; line-height: 1.35; overflow-wrap: break-word; }
    .rk-meta-sub { display: flex; align-items: center; justify-content: space-between; gap: 6px; min-width: 0; min-height: 32px; }
    .rk-time { flex: 1 1 auto; min-width: 0; font-family: var(--font-mono); font-size: 11px; line-height: 1.35; color: var(--muted); }
    .rk-ticket { display: grid; gap: 4px; margin: 10px 0 0; padding: 8px 10px; border-radius: 12px; background: var(--bg-soft); border: 1px dashed var(--line); }
    .rk-sale-row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 11.5px; }
    .rk-sale-label { font-weight: 800; color: var(--ink); }
    .rk-sale-status { border-radius: 999px; padding: 1px 7px; font-size: 10.5px; font-weight: 800; border: 1px solid var(--line); background: #fff; color: var(--muted); }
    .rk-sale-status.open { color: var(--mint-strong); border-color: var(--mint); background: var(--mint-soft); }
    .rk-sale-status.upcoming { color: var(--amber-strong); border-color: #FFD3A6; background: var(--amber-soft); }
    .rk-sale-status.closed { color: var(--muted); }
    .rk-sale-time { font-family: var(--font-mono); font-size: 11px; color: var(--muted); }
    .rk-walkin { justify-self: start; border-radius: 999px; padding: 2px 9px; font-size: 11px; font-weight: 800; }
    .rk-walkin.ok { color: var(--mint-strong); background: var(--mint-soft); border: 1px solid var(--mint); }
    .rk-walkin.ng { color: #b42318; background: #FDECEC; border: 1px solid #F5C2C0; }
    /* 액션 버튼 줄 — 남는 줄이 한 버튼만 밀려 어색하지 않게 각 줄을 가득 채워 정렬한다(콤팩트 패딩) */
    .rk-links { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
    .rk-link {
      display: inline-flex; flex: 1 1 auto; align-items: center; justify-content: center; min-height: 36px; padding: 0 10px;
      border-radius: 999px; border: 1.5px solid var(--line); background: #FFFDFB; color: var(--ink); font-size: 11px;
      font-weight: 800; text-decoration: none; white-space: nowrap; min-width: 0;
    }
    .rk-link.ticket { border-color: var(--pink); background: var(--pink-soft); color: var(--accent-strong); }
    .rk-link.map { border-color: var(--mint); background: var(--mint-soft); color: var(--mint-strong); }
    .rk-meta .rk-link.map { flex: 0 0 auto; margin-left: auto; min-height: 32px; padding: 0 10px; font-size: 11px; }
    .rk-link.mv { border-color: #d6c8f0; background: #f5efff; color: #5b4694; }
    .rk-link.team-cal { border-color: var(--pink); background: #FFF6E9; color: var(--accent-strong); font-weight: 900; }
    .rk-empty { text-align: center; font-size: 13px; font-weight: 800; color: var(--muted); padding: 18px 0; }
    .rk-note { margin: 4px 0 12px; padding: 10px 12px; border-radius: 14px; background: #fff; border: 1px solid var(--line); }
    .rk-note p { margin: 0 0 4px; font-size: 11.5px; color: var(--muted); line-height: 1.55; }
    @media (max-width: 420px) {
      .rk-thumb { flex-basis: 64px; width: 64px; height: 64px; }
      .rk-title { font-size: 15px; }
    }
    @media (max-width: 359.98px) {
      .rk-mem-ava { width: 46px; height: 46px; }
      .rk-mem-name { font-size: 10px; }
    }
    /* 모바일 터치 타깃 44px (T-364 P1) — 상단 네비·언어 전환·푸터 링크는
       landing.css 공용 값(34~42px)을 이 페이지에서만 올린다 */
    .hero-board { min-height: 36px; height: 36px; }
    .btn-prompt.secondary { min-height: 44px; }
    .lang-btn { min-height: 34px; min-width: 38px; }
    .footer-legal a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 6px; }
""".strip()


def _pr_banner_html(anchor_id: str) -> str:
    return (
        '<a class="pr-banner" id="%s" href="ads.html" data-aria-ko="공연·신인 홍보 신청" '
        'data-aria-ja="公演・新人PR申込" aria-label="공연·신인 홍보 신청">'
        '<span class="pr-badge" %s>PR · 홍보</span>'
        '<span class="pr-title" %s>신인 그룹 데뷔·공연 홍보 신청 — 이달의 신인 페이지에 실어 드립니다</span>'
        '<span class="pr-cta" %s>신청하기 →</span>'
        '</a>'
    ) % (
        esc(anchor_id),
        pa("PR · 홍보", "PR · 広告"),
        pa("신인 그룹 데뷔·공연 홍보 신청 — 이달의 신인 페이지에 실어 드립니다",
           "新人グループのデビュー・公演PR受付 — 今月の新人ページに掲載します"),
        pa("신청하기 →", "申し込む →"),
    )


def _hero_more_btn_html(is_open: bool = False, cls: str = "hero-board") -> str:
    """상단 탭 바 '더보기 ▾' 토글 버튼(2026-12-29). 모바일 3×2 그리드의 6번째 칸."""
    if is_open:
        return ('<button class="%s hero-more-btn" type="button" aria-expanded="true" aria-controls="hero-meta-more" '
                'data-ko="접기 ▴" data-ja="閉じる ▴" data-ko-more="더보기 ▾" data-ja-more="もっと見る ▾" '
                'data-ko-less="접기 ▴" data-ja-less="閉じる ▴">접기 ▴</button>') % cls
    return ('<button class="%s hero-more-btn" type="button" aria-expanded="false" aria-controls="hero-meta-more" '
            'data-ko="더보기 ▾" data-ja="もっと見る ▾" data-ko-more="더보기 ▾" data-ja-more="もっと見る ▾" '
            'data-ko-less="접기 ▴" data-ja-less="閉じる ▴">더보기 ▾</button>') % cls


def _hero_meta_html(current: str = PAGE_FILE) -> str:
    # 전 페이지 공통 상단 탭 순서(2026-12-28 승인): 랭킹 → 이달의 신인 → 뉴스 → 기념일 → 무료 → 주목 TOP 10 → 회장 가이드 → 내 원정
    # → 광고·홍보·배너 → 게시판 → 굿즈·체키 주문 → 공동구매 → 오시 게시판 → (맨 끝) 공연 일정
    # 2026-12-29: 모바일은 앞 5개(핵심) + '더보기' 토글만 3×2 그리드로 보이고, 나머지는 .hero-meta-more 안에서 펼쳐진다.
    links = (
        ("ranking.html", "🏆 랭킹", "🏆 ランキング"),
        (PAGE_FILE, H1_KO, H1_JA),
        ("news.html", "📰 뉴스", "📰 ニュース"),
        ("anniversary.html", "🎉 기념일", "🎉 記念日"),
        ("free-live.html", "🆓 무료", "🆓 無銭"),
        ("top.html", "🔥 주목 TOP 10", "🔥 注目TOP10"),
        ("venues.html", "🏟️ 회장 가이드", "🏟️ 会場ガイド"),
        ("planner.html", "🗓️ 내 원정", "🗓️ 参戦予定"),
        ("ads.html", "📣 광고·홍보·배너", "📣 広告・PR・バナー"),
        ("board.html", "🎟️ 게시판", "🎟️ 掲示板"),
        ("shop.html", "🛍 굿즈·체키 주문", "🛍 グッズ・チェキ注文"),
        ("groupbuy.html", "🎂 공동구매", "🎂 共同購入"),
        ("oshi-board.html", "👑 오시 게시판", "👑 推し掲示板"),
        ("idol-stay.html", "🎤 공연 일정", "🎤 公演日程"),
    )
    out = []
    for href, ko, ja in links:
        cur = ' aria-current="page"' if href == current else ""
        out.append('<a class="hero-board" href="%s"%s %s>%s</a>' % (esc(href), cur, pa(ko, ja), esc(ko)))
    core = "".join(out[:5])
    more = "".join(out[5:])
    return core + '<span class="hero-meta-more" id="hero-meta-more">' + more + '</span>' + _hero_more_btn_html(False)


_FOOTER_LINKS = (
    ("idol-stay.html", "🎤 공연 일정·숙소", "🎤 公演日程・宿泊"),
    ("planner.html", "🗓️ 내 원정 플래너", "🗓️ 参戦予定プランナー"),
    ("venues.html", "🏟️ 회장 가이드", "🏟️ 会場ガイド"),
    ("top.html", "🔥 주목 공연 TOP 10", "🔥 注目公演TOP10"),
    ("board.html", "🎟️ 정가양도·동행 게시판", "🎟️ 定価譲渡・同行 掲示板"),
    ("shop.html", "🛍 굿즈·체키 주문", "🛍 グッズ・チェキ注文"),
    ("groupbuy.html", "🎂 생일·기념일 공동구매", "🎂 生誕祭・記念日 共同購入"),
    ("anniversary.html", "🎉 기념일", "🎉 記念日"),
    ("ads.html", "📣 광고·홍보·배너", "📣 広告・PR・バナー"),
    ("oshi-board.html", "👑 오시 게시판", "👑 推し掲示板"),
    ("legal.html", "📄 이용약관·개인정보", "📄 利用規約・プライバシー"),
)


def _footer_html() -> str:
    links = "".join(
        '<a class="btn-prompt secondary" href="%s" %s>%s</a>' % (esc(href), pa(ko, ja), esc(ko))
        for href, ko, ja in _FOOTER_LINKS
    )
    return (
        '<section class="footer-card">'
        '<div class="footer-links">%s</div>'
        '<div class="footer-legal">'
        '<a href="legal.html#terms" %s>이용약관</a><span> · </span>'
        '<a href="legal.html#privacy" %s>개인정보</a><span> · </span>'
        '<a href="legal.html#tokushoho" %s>특상법</a>'
        '</div>'
        '</section>'
    ) % (
        links,
        pa("이용약관", "利用規約"), pa("개인정보", "プライバシー"), pa("특상법", "特商法"),
    )


def _head_html(jsonld_script: str) -> str:
    page_url = BASE_URL + PAGE_FILE
    # 2026-12-28 GSC 중복 canonical 정리 — 일본어 OGP 스텁(rookies-ja.html)은 색인 대상이 아니라
    # KO 원본으로 canonical을 모으므로, KO 쪽 hreflang ja(스텁 지목)는 두지 않는다.
    hreflang = (
        '  <link rel="alternate" hreflang="ko" href="%srookies.html">\n'
        '  <link rel="alternate" hreflang="x-default" href="%srookies.html">\n'
    ) % (BASE_URL, BASE_URL)
    return (
        '<!DOCTYPE html>\n'
        '<html lang="ko" data-lang="ko">\n'
        '<head>\n'
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '  <meta name="theme-color" content="#F2789B">\n'
        '  <title>%s</title>\n'
        '  <link rel="icon" type="image/png" href="assets/oshiste-mark.png">\n'
        '  <link rel="manifest" href="manifest.webmanifest">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="assets/icons/apple-touch-icon.png">\n'
        '  <meta property="og:title" content="%s">\n'
        '  <meta property="og:description" content="%s">\n'
        '  <meta property="og:image" content="%s">\n'
        '  <meta property="og:image:width" content="1200">\n'
        '  <meta property="og:image:height" content="630">\n'
        '  <meta property="og:image:alt" content="%s">\n'
        '  <meta name="description" content="%s">\n'
        '  <meta name="robots" content="index,follow">\n'
        '  <link rel="canonical" href="%s">\n'
        '%s'
        '  <meta property="og:type" content="website">\n'
        '  <meta property="og:url" content="%s">\n'
        '  <meta property="og:site_name" content="%s">\n'
        '  <meta property="og:locale" content="ko_KR">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        '  <meta name="twitter:image" content="%s">\n'
        '  <meta name="twitter:image:alt" content="%s">\n'
        '  <meta property="og:locale:alternate" content="ja_JP">\n'
        '  <meta name="twitter:title" content="%s">\n'
        '  <meta name="twitter:description" content="%s">\n'
        '  <meta name="author" content="%s">\n'
        '  <script src="assets/lang-detect.js?v=20261226"></script>\n'
        '  <link rel="stylesheet" href="assets/landing.css?v=20261230a">\n'
        '  <!-- OSHISTE_ROOKIES_JSONLD_START -->\n'
        '  %s\n'
        '  <!-- OSHISTE_ROOKIES_JSONLD_END -->\n'
        '  <meta name="google-site-verification" content="%s" />\n'
        '  <!-- Google tag (gtag.js) -->\n'
        '  <script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>\n'
        '  <script type="text/javascript">\n'
        '  window.dataLayer = window.dataLayer || [];\n'
        '  function gtag(){dataLayer.push(arguments);}\n'
        "  gtag('set', 'send_page_view', false);\n"
        "  gtag('js', new Date());\n"
        "  gtag('config', '%s');\n"
        "  gtag('event', 'page_view', { site_language: (window.OshisteLang && window.OshisteLang.detect && window.OshisteLang.detect() === 'ja') ? 'ja' : 'ko' });\n"
        '  </script>\n'
        '  <script src="assets/ga4-events.js?v=20261227" defer></script>\n'
        '  <script src="assets/home-btn.js?v=20261228a" defer></script>\n'
        '  <script src="assets/hero-more.js?v=20261229a" defer></script>\n'
        '  <style>\n%s\n  </style>\n'
        '  <link rel="stylesheet" href="assets/home-btn.css?v=20261228a">\n'
        '</head>\n'
    ) % (
        esc(TITLE_KO), esc(TITLE_KO), esc(DESC_KO), OG_IMAGE, OG_ALT, esc(DESC_KO), page_url, hreflang, page_url,
        SITE_NAME, OG_IMAGE, OG_ALT, esc(TITLE_KO), esc(DESC_KO), AUTHOR,
        jsonld_script, GSC_TOKEN, GA_ID, GA_ID, _RK_STYLE,
    )


def _jsonld_script(doc) -> str:
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return '<script type="application/ld+json">' + text + "</script>"


def _build_jsonld(events: list) -> str:
    page_url = BASE_URL + PAGE_FILE
    website = {
        "@type": "WebSite", "@id": WEBSITE_ID, "name": "오시스테 (Oshiste)",
        "alternateName": ["오시스테", "推しステ", "Oshiste"],
        "url": BASE_URL + "idol-stay.html", "inLanguage": ["ko", "ja"], "description": SITE_DESC,
    }
    webpage = {
        "@type": "CollectionPage", "@id": page_url + "#webpage", "url": page_url,
        "name": TITLE_KO, "description": DESC_KO, "inLanguage": ["ko", "ja"],  # T-375: KO+JA 토글 페이지
        "isPartOf": {"@id": WEBSITE_ID}, "breadcrumb": {"@id": page_url + "#breadcrumb"},
        "mainEntity": {"@id": page_url + "#events"},
    }
    crumb = {
        "@type": "BreadcrumbList", "@id": page_url + "#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "오시스테", "item": BASE_URL + "idol-stay.html"},
            {"@type": "ListItem", "position": 2, "name": H1_KO, "item": page_url},
        ],
    }
    elements = []
    for i, ev in enumerate(events, 1):
        # 루키 레코드는 titleKo/titleJa 를 쓰므로 landing.build_music_event 가 읽는 planner 필드로 맞춰 넘긴다.
        shim = dict(ev)
        shim["artistKo"] = ev.get("titleKo") or ev.get("titleJa") or ""
        shim["tourKo"] = ""
        shim["tourJa"] = ""
        node = landing.build_music_event(shim)
        node["@id"] = page_url + "#event-" + str(ev.get("id") or i)
        elements.append({"@type": "ListItem", "position": i, "item": node})
    item_list = {
        "@type": "ItemList", "@id": page_url + "#events", "name": H1_KO,
        "numberOfItems": len(elements), "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "itemListElement": elements,
    }
    return _jsonld_script({"@context": "https://schema.org", "@graph": [website, webpage, crumb, item_list]})


def _dday_label(start: str, today: datetime.date) -> str:
    try:
        d = datetime.date.fromisoformat(start)
    except ValueError:
        return ""
    days = (d - today).days
    if days == 0:
        return "D-DAY"
    return ("D-%d" % days) if days > 0 else ("D+%d" % (-days))


def _video_label(kind: str):
    if kind in _VIDEO_LIVE_KINDS:
        return "🎬 공식 라이브 영상 보기 ↗", "🎬 公式ライブ映像を見る ↗"
    return "🎬 대표곡·신작 MV 보기 ↗", "🎬 代表曲・新作MVを見る ↗"


def _member_names(m: dict):
    """멤버 표시 이름 쌍 (ko, ja) — KO 칸엔 일본어 0건, JA 칸엔 한글 0건.

    일본어뿐인 이름은 KO 칸을 비워 KO 모드에서 숨기고(지어낸 음역 금지), 한글뿐인 이름은 JA 칸을 비운다.
    """
    ja = str(m.get("name") or "").strip()
    ko = str(m.get("nameKo") or "").strip()
    if ko and JA_RE.search(ko):
        ko = ""
    if ja and HANGUL_RE.search(ja):
        ja = ""
    if not ko and ja and not JA_RE.search(ja):
        ko = ja
    if not ja and ko and not HANGUL_RE.search(ko):
        ja = ko
    return ko, ja


def _members_html(members) -> str:
    """검증된 멤버 목록 → 👥 멤버 N명 블록. 빈 목록이면 빈 문자열(섹션 전체 숨김)."""
    rows = []
    for m in members or []:
        if not isinstance(m, dict):
            continue
        ko, ja = _member_names(m)
        if not ko and not ja:
            continue
        rows.append((m, ko, ja))
    if not rows:
        return ""
    n = len(rows)
    head = ('<div class="rk-mem-head">'
            '<span class="rk-mem-title" %s>%s</span>'
            '<span class="rk-mem-count" %s>%s</span>'
            '</div>') % (
        pa("👥 멤버", "👥 メンバー"), esc("👥 멤버"),
        pa("%d명" % n, "%d人" % n), esc("%d명" % n),
    )
    # 사진이나 개인 X 가 하나라도 있으면 사진 그리드, 이름만 있으면 텍스트 칩.
    with_avatar = any(str(m.get("photo") or "") or str(m.get("xUrl") or "") for m, _, _ in rows)
    items = []
    if with_avatar:
        for m, ko, ja in rows:
            photo = str(m.get("photo") or "")
            x_url = str(m.get("xUrl") or "")
            ava = '<span class="rk-mem-ava%s">' % ("" if photo else " rk-mem-noimg")
            if photo:
                ava += ('<img class="rk-mem-photo" src="%s" alt="" loading="lazy" decoding="async">'
                        % esc(photo))
            ava += '<span class="rk-mem-ini" %s>%s</span></span>' % (
                pa(ko[:1] or "·", ja[:1] or "·"), esc(ko[:1] or "·"))
            cell = [ava, '<span class="rk-mem-name" %s>%s</span>' % (pa(ko, ja), esc(ko))]
            if x_url:
                aria_ko = ("%s X 프로필" % ko) if ko else "X 프로필"
                aria_ja = ("%s X プロフィール" % ja) if ja else "X プロフィール"
                # aria 라벨은 data-aria-* 로만 — data-ko/data-ja 를 달면 applyLang 이 𝕏 글자를 덮어쓴다.
                cell.append('<a class="rk-mem-x" href="%s" target="_blank" rel="noopener noreferrer" '
                            'data-aria-ko="%s" data-aria-ja="%s" aria-label="%s">%s</a>' % (
                                esc(x_url), esc(aria_ko), esc(aria_ja), esc(aria_ko), _X_ICON_SVG))
            items.append('<li class="rk-mem" data-member="%s">%s</li>' % (esc(ja or ko), "".join(cell)))
        grid = '<ul class="rk-mem-grid">%s</ul>' % "".join(items)
    else:
        for m, ko, ja in rows:
            items.append('<li class="rk-mem-chip" %s>%s</li>' % (pa(ko, ja), esc(ko)))
        grid = '<ul class="rk-mem-chips">%s</ul>' % "".join(items)
    return '<section class="rk-members" data-rk-members="%d" data-aria-ko="%s" data-aria-ja="%s" aria-label="%s">%s%s</section>' % (
        n, esc("멤버 %d명" % n), esc("メンバー %d人" % n), esc("멤버 %d명" % n), head, grid)


def render_card(ev: dict, today: datetime.date) -> str:
    ko, ja = KIND_LABELS.get(ev.get("kind") or "", ("신인", "新人"))
    bko, bja = BADGES.get(ev.get("badge") or "", ("신인", "新人"))
    parts = []
    parts.append('<article class="rk-card" data-rk-card data-id="%s" data-kind="%s" data-badge="%s" '
                 'data-month="%s" data-date="%s" data-team="%s" data-region-group="%s">' % (
                     esc(ev.get("id")), esc(ev.get("kind")), esc(ev.get("badge")),
                     esc(ev.get("month")), esc(ev.get("start")), esc(ev.get("teamKey")),
                     esc(event_region_group(ev))))
    parts.append('<div class="rk-head">')
    parts.append('<span class="rk-badge %s" %s>%s</span>' % (
        esc(ev.get("badge")), pa(bko, bja), esc(bko)))
    parts.append('<span class="rk-date" %s>%s</span>' % (
        pa(landing.fmt_date_ko(ev.get("start")), landing.fmt_date_ja(ev.get("start"))),
        esc(landing.fmt_date_ko(ev.get("start")))))
    dd = _dday_label(ev.get("start") or "", today)
    if dd:
        parts.append('<span class="rk-dday">%s</span>' % esc(dd))
    parts.append('</div>')

    profile = ev.get("teamProfile") or {}
    photo = str(profile.get("photo") or "")
    parts.append('<div class="rk-body">')
    if photo:
        parts.append('<div class="rk-thumb"><img class="rk-photo" src="%s" alt="팀 사진" '
                     'data-alt-ko="팀 사진" data-alt-ja="グループ写真" loading="lazy"></div>' % esc(photo))
    parts.append('<div class="rk-main">')
    raw_title_ko = ev.get("titleKo") or ev.get("titleJa")
    raw_title_ja = ev.get("titleJa") or ev.get("titleKo")
    title_ko = landing.protect_title(raw_title_ko)
    title_ja = landing.protect_title(raw_title_ja)
    title_ko_html = landing.protect_title_html(raw_title_ko)
    title_ja_html = landing.protect_title_html(raw_title_ja)
    parts.append('<h3 class="rk-title" %s data-ko-html="%s" data-ja-html="%s">%s</h3>' % (
        pa(title_ko, title_ja), esc(title_ko_html), esc(title_ja_html), title_ko_html))
    if profile.get("bioKo") or profile.get("bioJa"):
        parts.append('<p class="rk-bio" %s>%s</p>' % (
            pa(profile.get("bioKo") or "", profile.get("bioJa") or ""),
            esc(profile.get("bioKo") or "")))
    tko = str(ev.get("timeKo") or "").strip()
    tja = str(ev.get("timeJa") or tko).strip()
    parts.append('<div class="rk-meta">')
    if ev.get("venueKo") or ev.get("venueJa"):
        parts.append('<span class="rk-venue" %s>%s</span>' % (
            pa(ev.get("venueKo") or ev.get("venueJa"), ev.get("venueJa") or ev.get("venueKo")),
            esc(ev.get("venueKo") or ev.get("venueJa"))))
    sub = []
    if tko or tja:
        sub.append('<span class="rk-time" %s>%s</span>' % (
            pa(tko or tja, tja or tko), esc(tko or tja)))
    if str(ev.get("map") or "").startswith("https://"):
        sub.append('<a class="rk-link map" href="%s" target="_blank" rel="noopener" %s>'
                   '📍 지도</a>' % (esc(ev["map"]), pa("📍 지도", "🗺️ Googleマップ")))
    if sub:
        parts.append('<div class="rk-meta-sub">%s</div>' % "".join(sub))
    parts.append('</div>')  # rk-meta
    parts.append('</div>')  # rk-main
    parts.append('</div>')  # rk-body
    parts.append(_members_html(profile.get("members")))

    sales = ev.get("ticketSales") or []
    walk = str(ev.get("walkIn") or "unknown")
    if sales or walk in ("ok", "ng"):
        parts.append('<div class="rk-ticket">')
        for s in sales:
            st = str(s.get("status") or "")
            st_ko, st_ja = _SALE_STATUS_LABELS.get(st, ("", ""))
            s_ko, s_ja = _sale_dt(s.get("start")), _sale_dt(s.get("end"))
            if s_ko and s_ja:
                span = "%s ~ %s" % (s_ko, s_ja)
            elif s_ko:
                span = "%s ~" % s_ko
            elif s_ja:
                span = "~ %s" % s_ja
            else:
                continue
            parts.append('<div class="rk-sale-row">'
                         '<span class="rk-sale-label" %s>%s</span>%s'
                         '<span class="rk-sale-time">%s</span></div>' % (
                             pa(s.get("labelKo") or "", s.get("labelJa") or ""), esc(s.get("labelKo") or ""),
                             ('<span class="rk-sale-status %s" %s>%s</span>' % (esc(st), pa(st_ko, st_ja), esc(st_ko))
                              if st in _SALE_STATUS_LABELS else ""),
                             esc(span)))
        if walk in ("ok", "ng"):
            wko, wja = _WALKIN_LABELS[walk]
            nko, nja = str(ev.get("walkInNoteKo") or "").strip(), str(ev.get("walkInNoteJa") or "").strip()
            if nko and nja:
                wko, wja = "%s · %s" % (wko, nko), "%s・%s" % (wja, nja)
            parts.append('<span class="rk-walkin %s" data-rk-walkin="%s" %s>%s</span>' % (
                esc(walk), esc(walk), pa(wko, wja), esc(wko)))
        parts.append('</div>')

    links = []
    if str(ev.get("team") or "").strip():
        # 신인 카드 → idol-stay.html?team=<팀명> 원탭 연결: 팀 필터 안내 바 → 팀 공연 달력 → 해당 팀 공연 목록.
        team_ko, team_ja = "📅 이 팀 공연·숙소 보기", "📅 このチームの公演・宿泊を見る"
        links.append('<a class="rk-link team-cal" href="idol-stay.html?team=%s" %s>%s</a>' % (
            quote(str(ev.get("team")).strip(), safe=""), pa(team_ko, team_ja), esc(team_ko)))
    team_x = str(profile.get("xUrl") or "")
    if team_x.startswith("https://"):
        links.append('<a class="rk-link team-x" href="%s" target="_blank" rel="noopener noreferrer" %s>'
                     '𝕏 공식 X</a>' % (esc(team_x), pa("𝕏 공식 X", "𝕏 公式X")))
    vid = ev.get("video") or {}
    if str(vid.get("url") or "").startswith("https://"):
        vko, vja = _video_label(str(vid.get("videoKind") or ""))
        links.append('<a class="rk-link mv" href="%s" target="_blank" rel="noopener" %s>%s</a>' % (
            esc(vid["url"]), pa(vko, vja), esc(vko)))
    turl = str(ev.get("ticketUrl") or "")
    if turl.startswith(("https://", "http://")):
        links.append('<a class="rk-link ticket" href="%s" target="_blank" rel="noopener" %s>'
                     '🎫 티켓 보기 ↗</a>' % (esc(turl), pa("🎫 티켓 보기 ↗", "🎫 チケットを見る ↗")))
    durl = str(ev.get("detailUrl") or "")
    if durl.startswith(("https://", "http://")) and durl != turl:
        links.append('<a class="rk-link detail" href="%s" target="_blank" rel="noopener" %s>'
                     '상세 정보 ↗</a>' % (esc(durl), pa("상세 정보 ↗", "詳細情報 ↗")))
    if links:
        parts.append('<div class="rk-links">%s</div>' % "".join(links))

    parts.append('</article>')
    return "".join(parts)


def render_html(doc: dict, today: datetime.date) -> str:
    events = doc.get("events") or []
    counts = doc.get("counts") or {}
    total = counts.get("total", len(events))
    months = (doc.get("window") or {}).get("months") or []
    by_month = counts.get("byMonth") or {}
    # 지역 탭 건수 — 카드의 data-region-group 과 같은 기준(region + 회장·제목 단서 → tokyo / osaka / nagoya / fukuoka / other).
    region_counts = {key: 0 for key, _, _ in REGION_GROUPS}
    for ev in events:
        region_counts[event_region_group(ev)] += 1
    m1_ko, m1_ja = month_key_label(months[0]) if len(months) > 0 else ("", "")
    m2_ko, m2_ja = month_key_label(months[1]) if len(months) > 1 else ("", "")
    win_ko = "%s~%s" % (m1_ko, m2_ko) if m2_ko else m1_ko
    win_ja = "%s〜%s" % (m1_ja, m2_ja) if m2_ja else m1_ja
    sub_ko = "이번 달·다음 달(%s) 데뷔·신멤버·재시동 공연 %d건 · %s 기준" % (
        win_ko, counts.get("total", 0), landing.fmt_date_ko(today.isoformat()))
    sub_ja = "今月・来月（%s）のデビュー・新メンバー・再始動公演%d件・%s時点" % (
        win_ja, counts.get("total", 0), landing.fmt_date_ja(today.isoformat()))

    # 상단 요약 KPI 3칸 — data-rk-stat-v 로 JS 가 선택한 지역 기준 건수로 다시 쓴다.
    stats = (
        ("all", "전체", "すべて", counts.get("total", 0)),
        ("debut", "데뷔", "デビュー", counts.get("debut", 0)),
        ("member_restart", "신멤버·재시동", "新メンバー・再始動", counts.get("member_restart", 0)),
    )
    stat_cards = "".join(
        '<div class="stat-card"><span class="stat-k" %s>%s</span>'
        '<span class="stat-v" data-rk-stat-v="%s">%d</span><span class="stat-u" %s>%s</span></div>'
        % (pa(k_ko, k_ja), esc(k_ko), key, val, pa("건", "件"), esc("건"))
        for key, k_ko, k_ja, val in stats
    )
    stat_row = ('<section class="stat-row rk-stats" data-aria-ko="건수" data-aria-ja="件数" '
                'aria-label="건수">%s</section>' % stat_cards)

    def _chip(label_ko, label_ja, count):
        """필터 칩 문구 — 라벨 + 공백 + 숫자 + 단위(건/件) 로 전부 통일(괄호 없음).

        라벨은 data 속성으로 심어 JS 가 위→아래 단계별(cascade) 기준으로 숫자를 다시 계산한다.
        """
        text_ko, text_ja = "%s %d건" % (label_ko, count), "%s %d件" % (label_ja, count)
        extra = (' data-rk-chip-label-ko="%s" data-rk-chip-label-ja="%s"'
                 % (esc(label_ko), esc(label_ja)))
        return text_ko, text_ja, extra

    def _zero(count):
        """0건 칩 — 흐리게 보이되 클릭(선택·해제)은 그대로 가능하도록 클래스만 붙인다."""
        return " zero" if count == 0 else ""

    tko, tja, t_extra = _chip("전체", "すべて", total)
    tabs = ['<button class="rk-tab on%s" type="button" role="tab" aria-selected="true" '
            'data-rk-month-tab="all" %s%s>%s</button>' % (_zero(total), pa(tko, tja), t_extra, esc(tko))]
    if len(months) > 0:
        c = by_month.get(months[0], 0)
        tko, tja, t_extra = _chip("이번 달 · %s" % m1_ko, "今月・%s" % m1_ja, c)
        tabs.append('<button class="rk-tab%s" type="button" role="tab" aria-selected="false" '
                    'data-rk-month-tab="%s" %s%s>%s</button>' % (
                        _zero(c), esc(months[0]), pa(tko, tja), t_extra, esc(tko)))
    if len(months) > 1:
        c = by_month.get(months[1], 0)
        tko, tja, t_extra = _chip("다음 달 · %s" % m2_ko, "来月・%s" % m2_ja, c)
        tabs.append('<button class="rk-tab%s" type="button" role="tab" aria-selected="false" '
                    'data-rk-month-tab="%s" %s%s>%s</button>' % (
                        _zero(c), esc(months[1]), pa(tko, tja), t_extra, esc(tko)))
    # 지역 탭 — 전체 · 도쿄 · 오사카 · 나고야 · 후쿠오카 · 그 외.
    #   0건 지역도 숨기지 않고 .zero 로 흐리게 보여준다 — 수집이 늘어 재생성하면 숫자만 바뀐다.
    rko, rja, r_extra = _chip("전체", "すべて", total)
    rtabs = ['<button class="rk-region on%s" type="button" role="tab" aria-selected="true" '
             'data-rk-region-tab="all" %s%s>%s</button>' % (_zero(total), pa(rko, rja), r_extra, esc(rko))]
    for key, ko_lbl, ja_lbl in REGION_GROUPS:
        rc = region_counts.get(key, 0)
        rko, rja, r_extra = _chip(ko_lbl, ja_lbl, rc)
        rtabs.append('<button class="rk-region%s" type="button" role="tab" aria-selected="false" '
                     'data-rk-region-tab="%s" %s%s>%s</button>' % (_zero(rc), key, pa(rko, rja), r_extra, esc(rko)))
    kinds = []
    for key, ko_lbl, ja_lbl, kc in (
        ("all", "전체", "すべて", total),
        ("debut", "데뷔", "デビュー", counts.get("debut", 0)),
        ("member_restart", "신멤버·재시동", "新メンバー・再始動", counts.get("member_restart", 0)),
    ):
        kko, kja, k_extra = _chip(ko_lbl, ja_lbl, kc)
        on = key == "all"
        kinds.append('<button class="rk-kind%s%s" type="button" aria-pressed="%s" data-rk-kind-chip="%s" %s%s>%s</button>' % (
            " on" if on else "", _zero(kc), "true" if on else "false", key, pa(kko, kja), k_extra, esc(kko)))
    controls = (
        '<section class="rk-controls" data-aria-ko="지역·월·유형 필터" data-aria-ja="地域・月・タイプフィルター" '
        'aria-label="지역·월·유형 필터">'
        '<div class="rk-row"><span class="rk-row-label" aria-hidden="true" data-ko="지역" data-ja="地域">지역</span>'
        '<div class="rk-regions" role="tablist" data-aria-ko="지역 선택" data-aria-ja="地域を選択" '
        'aria-label="지역 선택">%s</div></div>'
        '<div class="rk-row"><span class="rk-row-label" aria-hidden="true" data-ko="월" data-ja="月">월</span>'
        '<div class="rk-tabs" role="tablist" data-aria-ko="월 선택" data-aria-ja="月を選択" '
        'aria-label="월 선택">%s</div></div>'
        '<div class="rk-row"><span class="rk-row-label" aria-hidden="true" data-ko="유형" data-ja="タイプ">유형</span>'
        '<div class="rk-kinds" role="group" data-aria-ko="유형" data-aria-ja="タイプ" aria-label="유형">%s</div></div>'
        '</section>' % ("".join(rtabs), "".join(tabs), "".join(kinds))
    )
    result_ko = "전체 %d건 중 %d건 표시" % (total, total)
    result_ja = "全%d件中 %d件表示" % (total, total)
    result_line = ('<p class="rk-result" id="rk-result" aria-live="polite" %s>%s</p>'
                   % (pa(result_ko, result_ja), esc(result_ko)))

    cards = "".join(render_card(ev, today) for ev in events)
    empty_hidden = " hidden" if events else ""
    empty = ('<p class="rk-empty" id="rk-empty"%s %s>조건에 맞는 신인 공연이 없어요.</p>'
             % (empty_hidden, pa("조건에 맞는 신인 공연이 없어요.", "条件に合う新人公演がありません。")))

    sec_head = (
        '<div class="sec-head"><h2 class="sec-title" id="h-rookies" %s>이번 달·다음 달 신인 공연</h2>'
        '<span class="sec-count" id="rk-sec-count" %s>%s</span></div>'
        '<p class="sec-sub" %s>공연 제목에 데뷔·신멤버·재시동 키워드가 있는 공연만 날짜순으로 보여줘요. '
        '상세·티켓은 공식 페이지에서 확인해 주세요.</p>'
    ) % (
        pa("이번 달·다음 달 신인 공연", "今月・来月の新人公演"),
        pa("%d건" % total, "%d件" % total),
        esc("%d건" % total),
        pa("공연 제목에 데뷔·신멤버·재시동 키워드가 있는 공연만 날짜순으로 보여줘요. 상세·티켓은 공식 페이지에서 확인해 주세요.",
           "公演タイトルにデビュー・新メンバー・再始動のキーワードがある公演だけを日付順に表示します。詳細・チケットは公式ページでご確認ください。"),
    )

    notes = (
        '<section class="rk-note">'
        '<p %s>제목에 데뷔·신멤버·재시동 키워드가 있는 공연만 담았어요. 기존 팀의 기념일·신의상·1st TOUR 공개는 뺐어요.</p>'
        '<p %s>끝난 공연은 자동으로 빠지고, 이번 달과 다음 달 공연을 매일 새로 분류해요.</p>'
        '<p %s>팀 사진·소개·멤버·대표 영상은 공식 확인된 프로필이 있는 팀만 표시해요.</p>'
        '</section>'
    ) % (
        pa("제목에 데뷔·신멤버·재시동 키워드가 있는 공연만 담았어요. 기존 팀의 기념일·신의상·1st TOUR 공개는 뺐어요.",
           "タイトルに「デビュー」「新メンバー」「再始動」などのキーワードがある公演だけを掲載。既存グループの周年・新衣装・1st TOUR は除外しています。"),
        pa("끝난 공연은 자동으로 빠지고, 이번 달과 다음 달 공연을 매일 새로 분류해요.",
           "終了した公演は自動で除外し、今月・来月の公演を毎日分類し直します。"),
        pa("팀 사진·소개·멤버·대표 영상은 공식 확인된 프로필이 있는 팀만 표시해요.",
           "グループ写真・紹介・メンバー・代表映像は、公式に確認できたプロフィールがあるグループのみ表示します。"),
    )

    inline_js = """<script>
(function () {
  "use strict";
  var state = { month: "all", kind: "all", region: "all" };
  var tabs = Array.prototype.slice.call(document.querySelectorAll("[data-rk-month-tab]"));
  var kinds = Array.prototype.slice.call(document.querySelectorAll("[data-rk-kind-chip]"));
  var regions = Array.prototype.slice.call(document.querySelectorAll("[data-rk-region-tab]"));
  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-rk-card]"));
  var stats = Array.prototype.slice.call(document.querySelectorAll("[data-rk-stat-v]"));
  var empty = document.getElementById("rk-empty");
  var result = document.getElementById("rk-result");
  var secCount = document.getElementById("rk-sec-count");
  var lastShown = cards.length;
  function currentLang() {
    var de = document.documentElement;
    var lang = (de && (de.getAttribute("data-lang") || de.getAttribute("lang"))) || "ko";
    return lang === "ja" ? "ja" : "ko";
  }
  function setPair(el, ko, ja) {
    if (!el) return;
    el.setAttribute("data-ko", ko);
    el.setAttribute("data-ja", ja);
    el.textContent = currentLang() === "ja" ? ja : ko;
  }
  function inRegion(card) {
    return state.region === "all" || card.getAttribute("data-region-group") === state.region;
  }
  function regionLabel(lang) {
    if (state.region === "all") return lang === "ja" ? "すべて" : "전체";
    for (var i = 0; i < regions.length; i++) {
      if (regions[i].getAttribute("data-rk-region-tab") === state.region) {
        var v = regions[i].getAttribute(lang === "ja" ? "data-rk-chip-label-ja" : "data-rk-chip-label-ko");
        if (v) return v;
      }
    }
    return state.region;
  }
  function scopeTotal() {
    var n = 0;
    cards.forEach(function (card) { if (inRegion(card)) n += 1; });
    return n;
  }
  function updateResult(shown) {
    // 건수 안내 — 선택한 지역 기준으로 "전체 36건 중 N건" / "도쿄 31건 중 N건" (JA: 全36件中 / 東京 31件中)
    var scope = scopeTotal();
    if (result) {
      var ko = state.region === "all"
        ? ("전체 " + scope + "건 중 " + shown + "건 표시")
        : (regionLabel("ko") + " " + scope + "건 중 " + shown + "건 표시");
      var ja = state.region === "all"
        ? ("全" + scope + "件中 " + shown + "件表示")
        : (regionLabel("ja") + " " + scope + "件中 " + shown + "件表示");
      setPair(result, ko, ja);
    }
    // 섹션 제목 옆 배지도 현재 표시 건수로 실시간 갱신
    if (secCount) setPair(secCount, shown + "건", shown + "件");
  }
  // 상단 요약 KPI 3칸 — 선택한 지역 기준(지역 필터만 반영)으로 전체·데뷔·신멤버·재시동 건수를 다시 쓴다.
  function updateStats() {
    stats.forEach(function (el) {
      var key = el.getAttribute("data-rk-stat-v") || "all";
      el.textContent = String(countCards("data-kind", key, inRegion));
    });
  }
  function cardMatches(card, skip) {
    if (skip !== "month" && state.month !== "all" && card.getAttribute("data-month") !== state.month) return false;
    if (skip !== "kind" && state.kind !== "all" && card.getAttribute("data-kind") !== state.kind) return false;
    if (skip !== "region" && state.region !== "all" && card.getAttribute("data-region-group") !== state.region) return false;
    return true;
  }
  function countCards(cardAttr, key, scope) {
    var n = 0;
    cards.forEach(function (card) {
      if (key !== "all" && card.getAttribute(cardAttr) !== key) return;
      if (scope && !scope(card)) return;
      n += 1;
    });
    return n;
  }
  function paintChip(btn, n) {
    var lko = btn.getAttribute("data-rk-chip-label-ko");
    var lja = btn.getAttribute("data-rk-chip-label-ja");
    if (lko === null || lja === null) return;
    setPair(btn, lko + " " + n + "건", lja + " " + n + "件");
    // 0건 칩은 흐리게(클래스만 — 클릭으로 선택·해제하는 건 그대로 가능)
    btn.classList.toggle("zero", n === 0);
  }
  // 필터 칩 건수 — 위→아래 단계별(cascade) 기준으로 다시 계산한다.
  //   1줄 지역 = 전체 기준 · 2줄 월 = 선택한 지역 기준 · 3줄 유형 = 선택한 지역+월 기준
  function updateChips() {
    function inRegionMonth(card) {
      return inRegion(card) && (state.month === "all" || card.getAttribute("data-month") === state.month);
    }
    regions.forEach(function (btn) {
      paintChip(btn, countCards("data-region-group", btn.getAttribute("data-rk-region-tab") || "all", null));
    });
    tabs.forEach(function (btn) {
      paintChip(btn, countCards("data-month", btn.getAttribute("data-rk-month-tab") || "all", inRegion));
    });
    kinds.forEach(function (btn) {
      paintChip(btn, countCards("data-kind", btn.getAttribute("data-rk-kind-chip") || "all", inRegionMonth));
    });
  }
  function refreshTexts() {
    updateResult(lastShown);
    updateChips();
    updateStats();
  }
  function apply() {
    var shown = 0;
    cards.forEach(function (card) {
      var show = cardMatches(card, null);
      card.hidden = !show;
      if (show) shown += 1;
    });
    tabs.forEach(function (t) {
      var on = t.getAttribute("data-rk-month-tab") === state.month;
      t.classList.toggle("on", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
    });
    kinds.forEach(function (t) {
      var on = t.getAttribute("data-rk-kind-chip") === state.kind;
      t.classList.toggle("on", on);
      t.setAttribute("aria-pressed", on ? "true" : "false");
    });
    regions.forEach(function (t) {
      var on = t.getAttribute("data-rk-region-tab") === state.region;
      t.classList.toggle("on", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
    });
    if (empty) empty.hidden = shown > 0;
    lastShown = shown;
    updateResult(shown);
    updateChips();
    updateStats();
  }
  tabs.forEach(function (t) {
    t.addEventListener("click", function () {
      state.month = t.getAttribute("data-rk-month-tab") || "all";
      apply();
    });
  });
  kinds.forEach(function (t) {
    t.addEventListener("click", function () {
      state.kind = t.getAttribute("data-rk-kind-chip") || "all";
      apply();
    });
  });
  regions.forEach(function (t) {
    t.addEventListener("click", function () {
      state.region = t.getAttribute("data-rk-region-tab") || "all";
      apply();
    });
  });
  // 언어 전환(KO/JA) 이 applyLang 으로 탭 이름·건수 안내를 바꾼 뒤, 건수 안내·배지·칩 숫자를 현재 언어로 한 번 더 맞춘다.
  var lt = document.getElementById("lang-toggle");
  if (lt) {
    lt.addEventListener("click", function () {
      refreshTexts();
      if (typeof window !== "undefined" && window.setTimeout) {
        window.setTimeout(refreshTexts, 0);
      }
    });
  }
  apply();
  // 멤버 사진 로드 실패 → 이니셜 원형으로 대체
  document.querySelectorAll("img.rk-mem-photo").forEach(function (img) {
    img.addEventListener("error", function () {
      var box = img.parentNode;
      if (box && box.classList) box.classList.add("rk-mem-noimg");
    });
  });
})();
</script>
"""

    head = _head_html(_build_jsonld(events))
    body = [
        '<body data-title-ko="%s" data-title-ja="%s" data-desc-ko="%s" data-desc-ja="%s">' % (
            esc(TITLE_KO), esc(TITLE_JA), esc(DESC_KO), esc(DESC_JA)),
        '<div class="wrap" data-today="%s" data-page="%s" data-generated="%s">' % (
            esc(today.isoformat()), esc(PAGE_FILE), esc(doc.get("generatedAt") or "")),
        '  <header class="hero">',
        '    <div class="hero-top">',
        '      <a class="hero-brand hero-home-link" href="idol-stay.html" aria-label="오시스테 홈으로" data-aria-ko="오시스테 홈으로" data-aria-ja="推しステ トップへ">',
        '        <img class="hero-logo" src="assets/oshiste-mark.png" alt="오시스테" data-alt-ko="오시스테" data-alt-ja="推しステ">',
        '        <h1><span class="hero-emoji">%s</span><span class="hero-title" %s>%s</span></h1>' % (
            esc(H1_EMOJI), pa(H1_TEXT_KO, H1_TEXT_JA), esc(H1_TEXT_KO)),
        '      </a>',
        '      <div class="hero-right"><a class="home-btn" href="idol-stay.html" aria-label="홈으로" data-aria-ko="홈으로" data-aria-ja="トップへ">🏠</a><button id="lang-toggle" class="lang-btn" type="button" '
        'data-aria-ko="언어 전환" data-aria-ja="言語切替" aria-label="언어 전환">JA</button></div>',
        '    </div>',
        '    <p class="hero-sub" %s>%s</p>' % (pa(sub_ko, sub_ja), esc(sub_ko)),
        '    <div class="hero-meta">%s</div>' % _hero_meta_html(),
        '  </header>',
        '  ' + _pr_banner_html("pr-banner-top"),
        '  ' + stat_row,
        '  ' + controls,
        '  ' + result_line,
        '  <main>',
        '    <section class="day-sec" id="rookies" aria-labelledby="h-rookies">',
        '      ' + sec_head,
        '      <div class="rk-list" id="rk-list">' + cards + '</div>',
        '      ' + empty,
        '    </section>',
        '    ' + notes,
        '    ' + _pr_banner_html("pr-banner-bottom"),
        '  </main>',
        '  ' + _footer_html(),
        '  <p class="note" %s>기준일: %s · 공연 일정·시각·티켓 정보는 주최자 사정으로 바뀔 수 있으니 공식 페이지에서 확인해 주세요.</p>' % (
            pa("기준일: %s · 공연 일정·시각·티켓 정보는 주최자 사정으로 바뀔 수 있으니 공식 페이지에서 확인해 주세요."
               % landing.fmt_date_ko(today.isoformat()),
               "基準日: %s・公演日・時間・チケット情報は主催者の都合で変わる場合があるので公式ページでご確認ください。"
               % landing.fmt_date_ja(today.isoformat())),
            esc(landing.fmt_date_ko(today.isoformat()))),
        '</div>',
        '<script src="assets/landing.js?v=20261226" defer></script>',
        inline_js.rstrip("\n"),
        '</body>',
        '</html>',
        '',
    ]
    return head + "\n".join(body)


def build_all(planner_events, today: datetime.date, now: datetime.datetime, teams_doc, videos_doc,
              base_dir: str = BASE):
    """data/idol_rookies.json + rookies.html 텍스트 두 개를 돌려준다(쓰기는 호출 측)."""
    doc, events = collect_rookies(planner_events, today, teams_doc, videos_doc, base_dir=base_dir, now=now)
    doc["generatedAt"] = now.isoformat(timespec="seconds")
    # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — events[].teamId.
    #    레지스트리에 없는 새 teamKey 는 derived_only 로 먼저 등록한다(불변식 b: 파생 teamId ⊆ data/team_ids.json).
    try:
        import build_team_ids
        import team_ids
        reg = build_team_ids.ensure_keys(
            base_dir, [(str(ev.get("team") or ev.get("teamKey") or ""), str(ev.get("teamKey") or ""))
                       for ev in (doc.get("events") or []) if isinstance(ev, dict) and ev.get("teamKey")],
            "rookies")
        if reg is not None:
            team_ids.stamp_rookies_doc(doc, reg)
    except Exception as exc:  # noqa: BLE001 — teamId 없이도 신인 페이지는 만든다
        print("ROOKIES team_ids skipped %s" % type(exc).__name__)
    json_text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    html_text = render_html(doc, today)
    return {"data/idol_rookies.json": json_text, "rookies.html": html_text}


# --------------------------------------------------------------------------- 단독 실행 (오프라인)

def _load_json(path: str):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv=None) -> int:
    """체크인된 planner JSON·teams·videos 로 rookies 두 파일만 다시 만든다(빈방 JSON은 건드리지 않음)."""
    argv = list(sys.argv[1:] if argv is None else argv)
    now = datetime.datetime.now(JST)
    today = now.date()
    for arg in argv:
        if arg.startswith("--today="):
            today = datetime.date.fromisoformat(arg.split("=", 1)[1])
    planner = _load_json(PLANNER_PATH)
    teams_doc = _load_json(TEAMS_PATH)
    try:
        videos_doc = _load_json(VIDEOS_PATH)
    except OSError:
        videos_doc = None
    docs = build_all(planner.get("events") or [], today, now, teams_doc, videos_doc, base_dir=BASE)
    for rel, text in docs.items():
        path = os.path.join(BASE, rel)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    doc = json.loads(docs["data/idol_rookies.json"])
    print("ROOKIES total=%d debut=%d member_restart=%d months=%s" % (
        doc["counts"]["total"], doc["counts"]["debut"], doc["counts"]["member_restart"],
        ",".join(doc["window"]["months"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
