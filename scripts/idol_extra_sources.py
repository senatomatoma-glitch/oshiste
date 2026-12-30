# -*- coding: utf-8 -*-
"""오시스테(推しステ) 추가 자동 수집 소스 — 티켓 플랫폼 + 주요 회장 공식 스케줄.

GitHub Actions(크레딧 0)에서 plain HTTP GET만으로 파싱 가능한 공개 페이지만 다룬다.
- 로그인·CAPTCHA·헤드리스 브라우저가 필요한 사이트(e+, ローチケ, ぴあ,
  Tower Records, HMV 등)는 넣지 않는다. (t.livepocket.jp 가 아니라 메인 `livepocket.jp/event/search`
  SSR HTML 은 Python GET 으로 읽히는 것을 2026-12-25 프로브에서 확인해 추가했다.)
- 소스 하나가 실패해도 나머지로 계속 진행한다(소스 단위 try/except).
- 수집 결과는 sync_idol_stay.collect_portal_sources 가 기존 포털과 같은 rec 형식으로 합쳐
  build_portal_events 의 중복 제거를 거친다.
"""
from __future__ import annotations

import datetime
import html
import json
import os
import re
import threading
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import event_goods_prices as _goods_prices

JST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; oshiste-sync/1.0; +https://oshiste.com/)"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 출연진(lineup) 최대 길이 (2026-12-29 라운드9) — 예전에는 파서·확장 경로곳곳에 [:30] 하드캡이 있어
# 대형 페스(예: ASTROFES 2027 -OSAKA- 55팀)의 출연진이 30팀에서 잘렸다. 200팀까지 보존한다(사실상 상한 없음).
# ⚠ lineup·performer·actors·tags·names 를 자를 때 이 상수를 쓴다 — [:30] 같은 숫자 하드캡을 다시 넣지 않는다.
LINEUP_MAX = 200

# 상세 캐시 경로(2026-12-29 라운드10 — 가격 자동 채우기). sync_idol_stay 의 enrich 경로와 같은 파일을 읽는다.
# 검색 레코드 단계에서도 캐시에 저장된 공식 상세 가격을 붙여야 data/idol_portal_events.json 의 빈 price 가 채워진다.
TD_DETAIL_CACHE_REL = os.path.join("data", "idol_ticketdive_cache.json")
TIGET_CACHE_REL = os.path.join("data", "idol_tiget_cache.json")

# --- 아이돌 판별(관련 팀명 또는 키워드) -----------------------------------------
_IDOL_KW = re.compile(
    r"アイドル|対バン|対バンライブ|定期公演|生誕祭|生誕ライブ|生誕公演|生誕|学園|ガールズ|"
    r"女子|フェス|FES|フェスティバル|サーキット|CIRCUIT|推し|卒業公演|卒業ライブ|"
    r"ワンマンライブ|ワンマンLIVE|ワンマン公演|お披露目|"
    r"デビューライブ|デビュー公演|デビューLIVE|IDOL|Idol|idol|TIF|mini ?TIF|乙女|少女|♡|"
    r"BIRTHDAY|バースデー|撮影会|チェキ|アイドルフェス|はばフェス|推し活"
)
# 오탐(개그·연극·세미나)을 막는 반대 신호 — 키워드가 있어도 이 단어가 제목에 있으면 뺀다.
_NOT_IDOL = re.compile(r"お笑い|演劇|ミュージカル|落語|コメディ|芝居|セミナー|商談会|見本市|展示会|スポーツ|公式戦|プロレス|格闘技|花火大会|マラソン")
# 굿즈 판매·예약 페이지가 공연 이름에 섞이는 경우(TIGET '朝練ガールズ５周年記念スウェット予約') — 공연이 아니다.
_GOODS_ONLY = re.compile(r"スウェット|Tシャツ|パーカー|トートバッグ|タオル|アクスタ|アクリルスタンド|生写真|ブロマイド|"
                        r"缶バッジ|キーホルダー|予約販売|通販")

# --- 비아이돌 밴드·아티스트 제외 규칙 (2026-12-27) -----------------------------------
# 라이브하우스·포털 자동 수집은 生誕·ワンマン 같은 키워드만으로 밴드·솔로 공연을 아이돌로 오인한다.
# 아이돌이 아닌 것으로 확인된 이름이 제목·출연진에 있으면 아이돌 공연이 아니라고 보고 뺀다.
# - DEVILOOF: 2015년 오사카 결성 4인조 데스코어(비주얼계 메탈) 밴드. 2023년 메이저 데뷔.
#   2026-12-27 「桂佑生誕ワンマン BIRTHDAY LIVE2026」(보컬 桂佑 생일 공연)이 生誕 키워드로 들어왔다.
# - EGG BRAIN: 고베·오사카에서 활동하는 멜로딕 펑크 록 밴드(2007년 결성).
# 2차(2026-12-27 「의심 건도 같이 정리해 줘」 승인): 같은 날 발견된 비아이돌 의심 건을 웹 공식 정보로
# 확인해 명백한 비아이돌만 아래에 추가했다.
# - GASTUNK: 도쿄 하드코어·헤비메탈 록 밴드(1983년 결성).
# - KRUELTY: 도쿄 데스/둠 메탈·하드코어 밴드(2017년 결성).
# - シナリオアート: 시가 출신 3인조 록 밴드(2009년 결성).
# - 松岡英明: 1986년 데뷔 솔로 싱어송라이터. 2026년 59세 생일 투어 生誕祭가 生誕 키워드로 들어왔다.
# - THE冠: 헤비메탈 보컬 冠徹弥의 솔로 프로젝트(전 So What?). 「新春大独演会〜笑う門には鉄兜ツアー2027〜」.
# - 草野華余子: 싱어송라이터·작곡가(LiSA「紅蓮華」작곡). 「Band Oneman Live 2027」·「(band style)」 밴드 편성 공연.
# 3차(2026-12-27, 아카네 T-363 「제외 추천」):
# - ZIYOLA: LOUD 록 밴드(TuneCore·TicketDive 공식). 2027-01-29 アメリカ村 DROP 「ZIYOLA再始動主催 E.D.E.N」 (auto-clubdrop-58428).
#   (Requiem HARU. 는 12/30 DROP 공연 자체가 혼합 공연일 수 있어 공연은 남기고 신인 목록(oshiste_rookies)에서만 뺀다.)
# - COUNTERPARTS: 미국 하드코어 밴드(BLOODAXE TOUR 일본 투어 상대 출연, auto-clubdrop-55850).
# - DRAIN: 하드코어 밴드(BLOODAXE TOUR, auto-clubdrop-53417).
# - NETH PRIERE CAIN: 비주얼계 밴드(梅田Zeela 1/21·1/22, auto-zeela-54420/54421).
# - the paddles: 록 밴드(FC 한정 라이브, auto-zeela-56384).
# - Amber's: 소니뮤직 2인 밴드·음악 유닛(auto-beyond-56376).
# - Crab 蟹 Club: 밴드(투어, auto-clubdrop-55079).
# - 超☆社会的サンダル: 록 밴드(FC 라이브, auto-vijon-56261).
# - soratobiwo: 밴드(15주년 원맨, auto-vijon-56961).
# - 畑歩: 싱어송라이터(생일 원맨, auto-bangboo-55873).
# - Adam's miss: 록 밴드(미니 앨범 투어, auto-beyond-56676). 데이터에 곱은따옴표 표기(Adam’s miss)도 있어 둘 다 둔다.
# - OneOnceOver: 밴드(원맨 투어, auto-varon-51962).
# - ベリーグッドマン: 일반 보컬 유닛(메이저 10주년 투어, portal-idol-388a543c06).
# - 大野瞬: 솔로 싱어송라이터(神戸ワンマンライブ, portal-tige-f88d883631·후속 편 portal-tige-167053ea0a).
# - トッポギ侍: 유튜버 이벤트(1부·2부, portal-live-6e5104975f/portal-live-3a302290d9).
# '久遠'(록 밴드 3rd EP「万華鏡」Release Tour 大阪編, auto-clubdrop-58179)은 동명 아이돌과 혼동될 수 있어
# 이름 규칙에 넣지 않고 sync_idol_stay.MANUAL_DROP_EVENT_IDS 에서 그 공연 ID만 정확히 뺀다.
# 'I♡DEVIL'·'Devil ANTHEM.' 같은 실제 아이돌이 부분 일치로 걸리지 않게 ASCII 이름은
# ASCII 영숫자 단어 경계로, 일본어 이름은 그대로 부분 일치로 대조한다.
NON_IDOL_BAND_NAMES = (
    "DEVILOOF", "EGG BRAIN",
    "COUNTERPARTS", "DRAIN", "NETH PRIERE CAIN", "the paddles", "Amber's",
    "Crab 蟹 Club", "超☆社会的サンダル", "soratobiwo", "Adam's miss", "Adam’s miss",
    "OneOnceOver",
    # 2026-12-27 세나님 확정: まみれた — V계 록밴드(아이돌 아님).
    "まみれた",
)
NON_IDOL_ARTIST_NAMES = (
    "GASTUNK", "KRUELTY", "シナリオアート",
    "松岡英明", "THE冠", "草野華余子",
    "ZIYOLA",
    "畑歩", "ベリーグッドマン", "大野瞬", "トッポギ侍",
    # 2026-12-27 세나님 확정: 架乃ゆら(배우·모델) · 斉藤雪乃(철도·라디오 탤런트) — 아이돌 아님.
    "架乃ゆら", "斉藤雪乃",
)
NON_IDOL_NAMES = NON_IDOL_BAND_NAMES + NON_IDOL_ARTIST_NAMES
_NON_IDOL_ASCII = re.compile(
    r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9])"
    % "|".join(r"[\s　]+".join(re.escape(part) for part in name.split())
               for name in NON_IDOL_NAMES if name.isascii()),
    re.I)
_NON_IDOL_JA = re.compile(
    "|".join(re.escape(name) for name in NON_IDOL_NAMES if not name.isascii()), re.I)
# 대학 경음악부·OBOG 라이브처럼 밴드 연주 단체의 아마추어 공연임이 분명한 표기.
# (대학 이름이 괄호에 붙은 대학 아이돌 팀 'ars puella (大阪芸術大学)' 같은 실제 아이돌은 걸리지 않는다.)
_NON_IDOL_CLUB = re.compile(r"軽音楽部|軽音部|OBOG\s*(?:年末)?ライブ|OB[・/／]OGライブ", re.I)
# 🚪 방탈출 게임(脱出ゲーム) 제외 (2026-12-28 세나님 캡처 IMG_5488~5490) — 최소 안전 규칙.
# TicketDive 「脱出ゲーム『囚われた親友と未来への手紙』」(GRIT at Shibuya · 東雲はる 4thLIVE 이벤트)이
# 아이돌 포털에 섞여 들어와 출연진(東雲はる·柊優花（声のみ）·DJ shotac)까지 地下 팀으로 등록됐다.
# 공연 이름·출연진 문자열에 '脱出ゲーム'가 있을 때만 빼는 좁은 규칙(아카네 전수 조사 전까지).
_ESCAPE_ROOM_RE = re.compile(r"脱出ゲーム")


def is_non_idol_band_text(text: str) -> bool:
    """제목·출연진 문자열에 비아이돌 밴드·아티스트 이름, 경음악부 공연 표기 또는 방탈출 게임(脱出ゲーム) 표기가 있으면 True."""
    t = text or ""
    return bool(_NON_IDOL_ASCII.search(t) or _NON_IDOL_JA.search(t) or _NON_IDOL_CLUB.search(t)
                or _ESCAPE_ROOM_RE.search(t))


def is_non_idol_band_record(rec: dict) -> bool:
    """포털 레코드의 제목·출연진에 비아이돌 밴드 이름이 있으면 True."""
    if not isinstance(rec, dict):
        return False
    parts = [rec.get("title"), rec.get("artist")]
    parts.extend(str(x) for x in (rec.get("lineup") or []))
    return is_non_idol_band_text(" ".join(str(p) for p in parts if p))

# --- 악수회·사인회·물관회(팬 접촉형) 키워드 -----------------------------------------
# 2026-12-26 세나님 승인: 握手会·サイン会·お渡し会·お話会·特典会·チェキ会·撮影会·物販·ミートグリート·ミニライブ도
# Python 자동 수집에 넣는다. TicketDive·TIGET 검색(q)과 LivePocket·Eventernote 키워드 검색에 같은 목록을 쓴다.
FANMEET_KEYWORDS = ("握手会", "サイン会", "お渡し会", "お話会", "お話し会", "特典会", "チェキ会", "撮影会", "物販",
                    "ミートグリート", "ミニライブ")
# チェキ 単独(例: ネットチェキ)도 팬 접촉형으로 본다.
_FANMEET_RE = re.compile("|".join(re.escape(w) for w in FANMEET_KEYWORDS + ("チェキ",)))
# 팬 접촉형은 이벤트 명칭만으로는 아이돌 근거가 약하다(달력·사진집 사인회, 히어로 촬영회 …) —
# 팀 DB 일치나 강한 아이돌 키워드(생誕·定期公演·リリースイベント …)가 함께 있을 때만 남긴다.
_IDOL_STRONG_KW = re.compile(
    r"アイドル|生誕祭|生誕ライブ|生誕公演|定期公演|ワンマン|対バン|フェス|FES|卒業公演|卒業ライブ|お披露目|"
    r"デビューライブ|デビュー公演|リリースイベント|リリース記念|ミニライブ|IDOL|Idol|TIF|BIRTHDAY|バースデー")
# 팬 접촉형 중 아이돌이 아님을 분명하는 말(달력·사진집·서적 사인회, 울트라맨 촬영회, 온라인 …).
_FANMEET_NOISE = re.compile(
    r"ウルトラ|ヒーロー|カレンダー|写真集|書籍|刊行|出版|トークショー|トークライブ|トークイベント|"
    r"サイン入り|抽選販売|オンライン|配信")


def is_fanmeet_idol(rec: dict, matcher: dict = None, team_names: set = None) -> bool:
    """악수회·사인회·물판회 같은 팬 접촉형 행사가 아이돌 관련인지.

    제목에 팬 접촉형 키워드가 있고 잡음(달력·사진집·울트라맨 촬영회 등)이 아니면서,
    출연진(팀 DB) 일치나 강한 아이돌 키워드(生誕·定期公演·リリースイベント …) 중 하나가 있을 때만.
    """
    title = str(rec.get("title") or "")
    if not _FANMEET_RE.search(title):
        return False
    if _FANMEET_NOISE.search(title) or _NOT_IDOL.search(title):
        return False
    lineup = rec.get("lineup") or []
    text = title + " " + " ".join(str(x) for x in lineup)
    if is_non_idol_band_text(text):
        return False
    if team_names:
        for nm in team_names:
            if _team_in_text(nm, text):
                return True
    if matcher:
        if _team_norm_hit(lineup, matcher):
            return True
        for nm in (matcher or {}).get("ja") or []:
            if nm and nm in text:
                return True
    return bool(_IDOL_STRONG_KW.search(text))


# --- 신인·데뷔 키워드 (2026-12-27) -------------------------------------------------
# 이달의 신인(rookies.html) 분류용. TicketDive·TIGET 검색(q)과 LivePocket 키워드 검색에 같은 목록을 쓴다.
# 키워드만으로 받지 않고 기존 아이돌 판별 필터(팀 DB 일치·강한 아이돌 키워드)와 데뷔·신인 근거를 함께 본다.
ROOKIE_KEYWORDS = ("デビュー", "プレデビュー", "お披露目", "新グループ", "結成", "初ライブ")
# 데뷔가 아닌 기존 팀의 기념·의상·투어 공개는 신인 검색 결과로 받지 않는다.
_ROOKIE_EXCLUDE = re.compile(
    r"周年|anniversary|アニバーサリー|新衣装|衣装お披露目|新曲|新アルバム|"
    r"1st\s*(?:(?:ONE[\s\-–—]?MAN|LIVE)\s*)*TOUR|FIRST\s*TOUR|初ツアー", re.I)
# 데뷔·신인 근거 (제목)
_ROOKIE_CORE = re.compile(
    r"デビュー|Debut|DEBUT|プレデビュー|お披露目|新グループ|結成|初ライブ|"
    r"1st\s*ONE[\s\-–—]?MAN|1st\s*LIVE|新メンバー|新体制|再始動", re.I)
# 아이돌 데뷔·신인 공연이라고 특정할 수 있는 강한 문구 (밴드·일반 1st LIVE 오탐 줄이기)
_ROOKIE_STRONG = re.compile(
    r"デビューライブ|デビューLIVE|デビュー公演|初ライブ|お披露目ライブ|新グループ|新メンバー|新体制|再始動|"
    r"1st\s*ONE[\s\-–—]?MAN|1st\s*LIVE|Debut\s*LIVE|Debut\s*Live|DEBUT\s*LIVE|DEBUT\s*ONEMAN|Debut\s*ONEMAN",
    re.I)


def is_rookie_idol(rec: dict, matcher: dict = None, team_names: set = None) -> bool:
    """신인·데뷔 키워드 검색 결과가 아이돌 라이브인지 — 기존 판별 필터와 데뷔·신인 근거를 함께 본다.

    - 제목에 신인·데뷔 키워드가 있고, 기념(周年)·신衣装·1st TOUR·노이즈가 아니어야 한다.
    - 출연진(팀 DB) 일치 또는 강한 아이돌/데뷔 문구가 있을 때만 받는다.
    """
    title = str(rec.get("title") or "")
    if not _ROOKIE_CORE.search(title):
        return False
    lineup = rec.get("lineup") or []
    text = title + " " + " ".join(str(x) for x in lineup)
    if (_ROOKIE_EXCLUDE.search(title) or _NOT_IDOL.search(title) or _GOODS_ONLY.search(title)
            or is_non_idol_band_text(text)):
        return False
    if team_names:
        for nm in team_names:
            if _team_in_text(nm, text):
                return True
    if matcher:
        if _team_norm_hit(lineup, matcher):
            return True
        for nm in (matcher or {}).get("ja") or []:
            if nm and nm in text:
                return True
    return bool(_IDOL_KW.search(text) or _ROOKIE_STRONG.search(title))


def _dedupe_keywords(*groups) -> tuple:
    """키워드 목록을 순서 그대로 합치고 중복만 뺀다(같은 검색을 두 번 보내지 않게)."""
    seen, out = set(), []
    for group in groups:
        for kw in group or ():
            if kw and kw not in seen:
                seen.add(kw)
                out.append(kw)
    return tuple(out)


def _load_team_names() -> set:
    """data/idol_teams.json 의 아이돌 팀명(target_type=idol) 집합 — 출연진 매칭용.
    아티스트·밴드(target_type=artist) 행은 넣지 않는다(록 밴드가 아이돌 이벤트로 새지 않게).
    """
    out = set()
    try:
        with open(os.path.join(BASE, "data", "idol_teams.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        for t in (doc.get("teams") or []):
            if not isinstance(t, dict):
                continue
            if str(t.get("target_type") or "").strip().lower() != "idol":
                continue
            for k in ("name", "nameKo"):
                v = str(t.get(k) or "").strip()
                if len(v) >= 3:
                    out.add(v)
    except Exception:  # noqa: BLE001
        pass
    return out


def _team_in_text(nm: str, text: str) -> bool:
    if nm.isascii():
        return re.search(r"(?<![A-Za-z0-9])%s(?![A-Za-z0-9])" % re.escape(nm), text, re.I) is not None
    return nm in text


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def is_idol_relevant(text: str, team_names: set, strict: bool = False) -> bool:
    """아이돌 관련 공연인지 판정. strict=True(회장 공식 스케줄)이면 ASCII 팀명은
    우연히 겹치기 쉬워(예: 'Unity') 쓰지 않고 일본어 팀명·강한 키워드만 쓴다."""
    t = text or ""
    if _NOT_IDOL.search(t) or _GOODS_ONLY.search(t) or is_non_idol_band_text(t):
        return False
    if _IDOL_KW.search(t):
        return True
    if team_names:
        for nm in team_names:
            if strict and nm.isascii():
                continue
            if _team_in_text(nm, t):
                return True
    return False


# --- target_type=idol 팀 매처(출연진 정확 일치용) --------------------------------------------
# 이벤트 출연진 이름을 data/idol_teams.json(target_type=idol)의 팀명·nameKo 와 정규화(_norm)
# 기준 '정확 일치'로만 대조한다. 부분 문자열 검색은 'Unity' 가 'Community' 안에서 걸리는
# 식의 ASCII 오탐을 만들어 쓰지 않는다. 부분 일치가 필요한 곳은 일본어 팀명(4자 이상)만.
def _load_team_matcher() -> dict:
    """target_type=idol 팀 매처.

    - norm: 정규화 팀명 집합(정확 일치)
    - trusted: 그중 신뢰 근거가 있는 팀(수동 큐레이션 source·major 구분·evidence 있음).
      자동 수집 기본값(idol)만 붙은 지하 라이브하우스 밴드(예: EGG BRAIN·DEVILOOF)를
      아이돌로 오인하지 않도록 strict 필터에서는 trusted 만 쓴다.
    - ja: 일본어 팀명(4자 이상, 제목 부분 일치용).
    """
    out = {"norm": set(), "trusted": set(), "ja": []}
    try:
        with open(os.path.join(BASE, "data", "idol_teams.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        for t in (doc.get("teams") or []):
            if not isinstance(t, dict):
                continue
            if str(t.get("target_type") or "").strip().lower() != "idol":
                continue
            ok = ((str(t.get("category") or "") == "major")
                  or ("curated" in (t.get("sources") or []))
                  or bool(str(t.get("evidence") or "").strip()))
            for k in ("name", "nameKo"):
                v = str(t.get(k) or "").strip()
                if not v:
                    continue
                n = _norm(v)
                if not n:
                    continue
                if v.isascii() and len(n) < 3:
                    continue
                if (not v.isascii()) and len(n) < 2:
                    continue
                out["norm"].add(n)
                if ok:
                    out["trusted"].add(n)
                if (not v.isascii()) and len(v) >= 4 and v not in out["ja"]:
                    out["ja"].append(v)
    except Exception:  # noqa: BLE001
        pass
    return out


def _team_norm_hit(names, matcher, trusted_only: bool = False) -> bool:
    norms = (matcher or {}).get("trusted" if trusted_only else "norm") or set()
    for nm in names or []:
        n = _norm(str(nm or ""))
        if n and n in norms:
            return True
    return False


def _clean(fragment: str) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment or "", flags=re.S)
    s = re.sub(r"<br\s*/?>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def http_get(url: str, timeout: int = 20, encoding: str | None = None) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "ja"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    if encoding:
        return raw.decode(encoding, "replace")
    return raw.decode("utf-8", "replace")


# --- 병렬 수집 도우미 (2026-12-27 도쿄 2차 대확장) ----------------------------------
# 포털을 전면 개방하면 요청이 수백 건으로 늘어난다 — 15분 job 한도 안에서 돌도록 소스별로
# ThreadPoolExecutor(6) 로 받되, 상대 사이트 예의를 위해 *호스트별 동시 요청 ≤3*,
# *전체 동시 요청 ≤8* 로 제한한다(스레드마다 짧은 슬립도 그대로 둔다).
FETCH_PER_HOST = 3
FETCH_WORKERS = 6
FETCH_TOTAL_LIMIT = 8
_HOST_SEMS = {}
_HOST_SEM_LOCK = threading.Lock()
_TOTAL_FETCH_SEM = threading.BoundedSemaphore(FETCH_TOTAL_LIMIT)


def _host_key(url: str) -> str:
    try:
        return url.split("//", 1)[1].split("/", 1)[0].lower()
    except Exception:  # noqa: BLE001
        return ""


def host_semaphore(url: str, per_host: int = FETCH_PER_HOST):
    """URL 호스트별 세마포어(기본 동시 3). 테스트에서도 같은 객체를 재사용한다."""
    key = _host_key(url)
    with _HOST_SEM_LOCK:
        sem = _HOST_SEMS.get(key)
        if sem is None:
            sem = threading.BoundedSemaphore(per_host)
            _HOST_SEMS[key] = sem
        return sem


def http_get_limited(url: str, timeout: int = 20, encoding: str | None = None) -> str:
    """호스트별 ≤3·전체 ≤8 동시 요청 상한을 지키며 http_get 을 부른다(스레드 풀에서 사용)."""
    with host_semaphore(url):
        with _TOTAL_FETCH_SEM:
            return http_get(url, timeout=timeout, encoding=encoding)


def map_parallel(fn, items, workers: int = FETCH_WORKERS) -> list:
    """ThreadPoolExecutor 로 fn(item) 을 병렬 실행 → 결과 리스트(입력 순서 유지)."""
    items = list(items)
    if len(items) <= 1 or workers <= 1:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as pool:
        return list(pool.map(fn, items))


def merge_source_stats(st: dict, local: dict) -> None:
    """병렬 작업 하나가 모은 지역 통계(pages_ok·records·kept·errors…)를 소스 통계에 합산한다."""
    for k in ("pages_ok", "pages_failed", "records", "kept", "word_pages"):
        if local.get(k):
            st[k] = st.get(k, 0) + local[k]
    for err in local.get("errors") or []:
        st.setdefault("errors", []).append(err)


def _hhmm(s: str) -> str:
    m = re.search(r"(\d{1,2})[:：](\d{2})", s or "")
    if not m:
        return ""
    h, mi = int(m.group(1)), m.group(2)
    if 0 <= h <= 29:
        return "%02d:%s" % (h % 24 if h < 24 else h, mi) if h < 24 else "24+%02d:%s" % (h - 24, mi)
    return ""


def _iso(d: datetime.date) -> str:
    return d.isoformat()


# --------------------------------------------------------------------------- 티켓 판매 일정 · 당일권(워크인)
# 카드 1줄 요약·상세 팝업에 쓰는 판매 회차(선행/일반/추첨/선착)와 당일권(워크인) 가능 여부.
# 정직 원칙: 공식 페이지·티켓 정보에 실제로 적힌 값만. 언급이 없으면 당일권은 반드시 unknown.
_TICKET_KIND_LABELS_KO = {"lottery": "추첨", "first": "선착 판매", "general": "일반 판매", "other": "티켓 판매"}
_TICKET_LABEL_WORDS = (
    ("プレイガイド", "플레이가이드"), ("オフィシャル", "공식"), ("チケット", "티켓"), ("先行抽選", "선행 추첨"), ("先行販売", "선행 판매"),
    ("先行", "선행"), ("抽選", "추첨"), ("先着", "선착"), ("一般", "일반"), ("前売券", "사전권"),
    ("前売り", "사전"), ("前売", "사전"), ("販売", "판매"), ("受付", "접수"), ("発売", "판매"),
    ("当日券", "당일권"), ("当日", "당일"),
    ("女性", "여성"), ("学生", "학생"), ("学割", "학생 할인"), ("会員", "회원"),
    ("先行抽選", "선행 추첨"), ("限定", "한정"), ("追加", "추가"), ("再販", "재판매"),
    ("超先行抽選", "초선행 추첨"), ("超先行", "초선행"),
    # 좌석·에리어·관람권 — 예전에는 일본어가 남아 "선착 판매/추첨"으로 뭉개졌다 (T-362 #15/#36~#38).
    ("優先エリア", "우선 에리어"), ("一般エリア", "일반 에리어"),
    ("元町中華街エリア", "모토마치추카가이 에리어"), ("横浜駅エリア", "요코하마역 에리어"),
    ("赤レンガ倉庫エリア", "아카렌가 창고 에리어"), ("エリア", "에리어"),
    ("観覧券", "관람권"), ("優先", "우선"), ("特等", "특등"), ("特典会", "특전회"), ("特典", "특전"),
    ("指定席", "지정석"), ("自由席", "자유석"), ("前方", "전방"), ("後方", "후방"),
    ("カメラ", "카메라"), ("席", "석"), ("1次", "1차"), ("2次", "2차"), ("3次", "3차"),
    ("一次", "1차"), ("二次", "2차"), ("三次", "3차"), ("次", "차"), ("枚", "매"),
    ("18歳未満", "18세 미만"), ("割引", "할인"), ("参加", "참가"), ("無銭", "무료"),
    ("囲み写メ付き", "단체 사진메일 포함"), ("写メ", "사진메일"),
    ("申し込みはこちら！", "신청은 이쪽!"), ("申し込みはこちら!", "신청은 이쪽!"), ("事前決済", "사전 결제"),
    ("Tシャツ付き", "T셔츠 포함"), ("通しチケット", "통합 티켓"),
    ("チケのみ", "티켓만"), ("優先のみ", "우선만"), ("のみ", "만"), ("付き", "포함"),
    # 지역별 티켓(愛知 Sチケット 등)
    ("北海道", "홋카이도"), ("宮城", "미야기"), ("岐阜", "기후"), ("愛知", "아이치"),
    ("大阪", "오사카"), ("福岡", "후쿠오카"), ("沖縄", "오키나와"), ("東京", "도쿄"),
    ("京都", "교토"), ("兵庫", "효고"), ("名古屋", "나고야"),
)
_JP_CHAR_RE = re.compile(r"[ぁ-ゖァ-ヺヽヾー一-龯]")
_HANGUL_CHAR_RE = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")


def ticket_sale_kind(label_ja: str, reception_type: str = "") -> str:
    """TicketDive receptionType·표기 라벨 → lottery | first | general | other."""
    s = unicodedata.normalize("NFKC", str(label_ja or ""))
    rt = str(reception_type or "").strip().lower()
    if rt == "lottery" or "抽選" in s:
        return "lottery"
    if rt == "first" or "先着" in s:
        return "first"
    if rt == "general" or "一般" in s or "先行" in s or "前売" in s:
        return "general"
    return "other"


def ticket_sales_label_ko(label_ja: str, kind: str = "") -> str:
    """일본어 판매 회차·좌석 이름(예: 先行抽選·抽選 SS席·優先エリアチケット) → 한국어 표시 라벨.

    좌석 등급(SS/S/A석)·회차(2차)·에리어·지역을 날리지 않는다(T-362 #15).
    단어 치환으로 남은 일본어는 ja_to_ko 로 이어서 옮기고, 그래도 읽을 수 없으면
    종류 라벨로 폴백한다.
    """
    s = unicodedata.normalize("NFKC", str(label_ja or "")).strip()
    s = re.sub(r"^(?:修正\s*)?[（(][^）)]{1,12}[）)]\s*", "", s)
    out = s
    for ja, ko in sorted(_TICKET_LABEL_WORDS, key=lambda x: -len(x[0])):
        out = out.replace(ja, ko + " ")
    out = re.sub(r"\s+", " ", out).strip(" ・-_/")
    # 'SS 석' / 'S 티켓' → 'SS석' / 'S티켓', '카메라 석' → '카메라석'
    out = re.sub(r"([A-Za-z0-9])\s+(티켓|석|관람권)", r"\1\2", out)
    out = re.sub(r"(카메라)\s+(석)", r"\1\2", out)
    out = out.replace("・", "·")
    out = re.sub(r"\s+([)\]】），,>])", r"\1", out)
    out = re.sub(r"([(\[【（<])\s+", r"\1", out)
    out = re.sub(r"\s*·\s*", "·", out)
    out = re.sub(r"\s*~\s*", "~", out)
    out = re.sub(r"\s+", " ", out).strip(" ・-_/")
    if _JP_CHAR_RE.search(out):
        try:
            from idol_ja_ko import ja_to_ko
            out = ja_to_ko(out)
        except Exception:  # noqa: BLE001 - 사전을 못 읽어도 라벨 폴백은 유지
            pass
        out = out.replace("・", "·")
        out = re.sub(r"\s+([)\]】），,>])", r"\1", out)
        out = re.sub(r"([(\[【（<])\s+", r"\1", out)
        out = re.sub(r"\s*·\s*", "·", out)
        out = re.sub(r"\s*~\s*", "~", out)
        out = re.sub(r"\s+", " ", out).strip(" ・-_/")
    # '抽選 2次抽選S席' 처럼 같은 말이 두 번 나오면 앞의 중복만 덜어 낸다.
    out = re.sub(r"^(추첨)\s+(?=.*추첨)", "", out)
    out = re.sub(r"^선착\s+(?=.*선착)", "", out)
    if not out or _JP_CHAR_RE.search(out) or not _HANGUL_CHAR_RE.search(out):
        return _TICKET_KIND_LABELS_KO.get(str(kind or ""), "티켓 판매")
    return out


def jst_iso(value) -> str:
    """'2026-12-26T13:00:00.000Z' 등 → JST ISO '2026-12-26T22:00+09:00' (날짜만이면 그대로)."""
    if value is None:
        return ""
    s = str(value).strip()
    if not s:
        return ""
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s
    try:
        dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        m = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{1,2}):(\d{2})", s)
        if not m:
            return ""
        return "%sT%02d:%s+09:00" % (m.group(1), int(m.group(2)), m.group(3))
    if dt.tzinfo is not None:
        dt = dt.astimezone(JST)
    return dt.strftime("%Y-%m-%dT%H:%M+09:00")


def _sale_dt(value, end: bool = False):
    s = str(value or "").strip()
    if not s:
        return None
    try:
        if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
            dt = datetime.datetime.fromisoformat(s + ("T23:59" if end else "T00:00"))
        else:
            dt = datetime.datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=JST)
    return dt.astimezone(JST)


def ticket_sale_status(start, end, now: datetime.datetime) -> str:
    """판매 회차 상태 — 지금 시각(JST) 기준. open | upcoming | closed | ''."""
    s = _sale_dt(start, False)
    e = _sale_dt(end, True)
    if s is None and e is None:
        return ""
    if s is not None and now < s:
        return "upcoming"
    if e is not None and now > e:
        return "closed"
    return "open"


def finalize_ticket_sales(sales, now: datetime.datetime) -> list:
    """ticketSales 목록에 지금 시각 기준 status 를 채워 돌려준다(원본은 건드리지 않는다).

    TicketDive 공식 응답이 受付終了(status == "closed")인 회차는 마감 시각(endApply) 전이라도
    "closed" 로 둔다 — 공식 상태가 시각 계산보다 우선한다.
    """
    out = []
    for s in sales or []:
        if not isinstance(s, dict):
            continue
        row = dict(s)
        official_closed = (str(row.get("receptionStatus") or "").strip().lower() == "closed"
                           or str(row.get("status") or "").strip().lower() == "closed")
        if official_closed:
            row["status"] = "closed"
        else:
            row["status"] = ticket_sale_status(row.get("start"), row.get("end"), now)
        out.append(row)
    out.sort(key=lambda r: (str(r.get("start") or "9999"), str(r.get("end") or "")))
    return out


# 당일권(워크인) — 공식 설명·티켓 정보에 적힌 '명확한 문구'가 있을 때만 ok/ng.
# 언급이 없거나 애매하면 언제나 unknown (추정 금지).
# 1) 강한 NG(당일권 없음 단정) → 2) 명확한 OK 근거 → 3) 약한 NG(전매만·사전예약제) → 4) 매진 표기.
# "前売券が完売した場合、当日券の販売はございません" 같은 조건부 문구는 NG 로 보지 않는다.
_WALKIN_HARD_NG = (
    (re.compile(r"当日券[^\n。]{0,16}?(?:販売|発売|取扱|取り扱い|予定)[^\n。]{0,6}?(?:なし|無し|無|ありません|ございません|未定|中止|行いません|いたしません)"),
     "当日券なし", "당일권 없음"),
    (re.compile(r"当日券\s*(?:は|も|が)?\s*(?:なし|無し|無|ありません|ございません|未定|中止|不可)"),
     "当日券なし", "당일권 없음"),
    (re.compile(r"当日券\s*[:：]\s*(?:なし|無し|無)"), "当日券なし", "당일권 없음"),
    (re.compile(r"当日(?:の)?(?:チケット|券)?\s*(?:の)?\s*(?:販売|発売)\s*(?:は|も)?\s*(?:なし|無し|ありません|ございません|行いません|いたしません)"),
     "当日券なし", "당일권 없음"),
)
_WALKIN_WEAK_NG = (
    (re.compile(r"(?:前売|前売り|前売券)[^\n。]{0,4}?(?:のみ|だけ)"), "前売のみ", "사전 판매만", None),
    (re.compile(r"事前予約\s*(?:のみ|制|必須)"), "事前予約のみ", "사전 예약만", re.compile(r"(公演|ライブ|イベント|入場|チケット|全席|席|ステージ)")),
    (re.compile(r"完全\s*(?:事前)?予約\s*制"), "完全予約制", "완전 예약제", re.compile(r"(公演|ライブ|イベント|入場|チケット|全席|席|ステージ)")),
    (re.compile(r"全席\s*予約\s*制"), "全席予約制", "전석 예약제", None),
)
_WALKIN_COND_RE = re.compile(r"(場合|とき|時は|際は|次第)")
_WALKIN_OPT = r"(?:\s*[（(【\[][^）)】\]]{1,10}[）)】\]])?"
_DAY_LABEL = r"(?:[【\[（(]\s*)?当日(?:券|チケット)?(?:\s*[】\]）)])?"
_WALKIN_OK_PLUS_RE = re.compile(
    _DAY_LABEL + _WALKIN_OPT + r"\s*(?:あり|有り)?\s*(?:各種|各|一般|優先|前方|エリア)?\s*(?:[+＋]|プラス)\s*[¥￥]?\s*([\d,]+)\s*円?"
    r"(?!\s*(?:[DＤ]|ドリンク|drink|ドリンク代|[名枚回杯]))")
_WALKIN_OK_YEN_RE = re.compile(
    _DAY_LABEL + _WALKIN_OPT +
    r"\s*(?:あり|有り)?\s*(?:各種|各|一般|優先|前方)?\s*[:：]?\s*(?:[¥￥]\s*([\d,]+)|([\d,]+)\s*円)")
_WALKIN_OK_SLASH_RE = re.compile(r"当日\s*[:：/]\s*[¥￥]?\s*(\d[\d,]{1,6})(?![\d:時])")
_WALKIN_OK_ORDER_RE = re.compile(r"前売[^\n。]{0,6}?(?:→|⇒|>|＞)[^\n。]{0,4}?当日")
_WALKIN_OK_ADVDOOR_RE = re.compile(r"ADV\s*/\s*DOOR", re.I)
_WALKIN_OK_DAYPRICE_RE = re.compile(r"当日料金")
_WALKIN_OK_DAYSALE_RE = re.compile(r"当日のみ販売")
_SOLD_OUT_TEXT_RE = re.compile(r"sold\s*out|完売(?!間近|予定|前)|売り切れ|売切(?!間近|目前)", re.I)
# 무료 설명문의 매진 표기는 이런 조건부·바람·상품 문구를 빼고만 근거로 인정한다.
_SOLD_OUT_SKIP_RE = re.compile(r"(場合|目指|目標|可能性|予定|商品|物販|グッズ|恐れ|おそれ|かも)")
_WALKIN_WEAK_SKIP_RE = re.compile(r"(パック|お弁当|お渡し|物販|グッズ|商品|フード|ドリンク|チェキ|特典)")


def _walkin_sentence(t: str, start: int, end: int) -> str:
    s = max(t.rfind("。", 0, start), t.rfind("\n", 0, start)) + 1
    ends = [x for x in (t.find("。", end), t.find("\n", end)) if x >= 0]
    e = min(ends) if ends else len(t)
    return t[s:e]


def _walkin_unconditional_hit(t: str, rx) -> bool:
    """NG 문구가 조건문("〜した場合、当日券はありません") 안에 있으면 NG 로 보지 않는다."""
    for m in rx.finditer(t):
        if _WALKIN_COND_RE.search(_walkin_sentence(t, m.start(), m.end())):
            continue
        return True
    return False


def _walkin_weak_ng(t: str):
    for rx, nja, nko, ctx in _WALKIN_WEAK_NG:
        for m in rx.finditer(t):
            sent = _walkin_sentence(t, m.start(), m.end())
            if _WALKIN_COND_RE.search(sent):
                continue
            # 物販・フード・特典の予約 문구는 공연 당일권과 무관하다.
            if _WALKIN_WEAK_SKIP_RE.search(sent):
                continue
            if ctx is not None and not ctx.search(sent):
                continue
            return nja, nko
    return None


def _walkin_plain_mention(t: str) -> bool:
    """'当日券' 라는 말이 있다는 것만으로 OK 를 주지 않는다 — 조건부 부재 문장("完売した場合、当日券はありません")은 빼고 본다."""
    for m in re.finditer(r"当日券", t):
        sent = _walkin_sentence(t, m.start(), m.end())
        if any(rx.search(sent) for rx, _, _ in _WALKIN_HARD_NG):
            continue
        if _WALKIN_COND_RE.search(sent) and re.search(r"(ございません|ありません|なし|無し|無)", sent):
            continue
        return True
    return False


def _walkin_sold_out(t: str):
    for m in _SOLD_OUT_TEXT_RE.finditer(t):
        if _SOLD_OUT_SKIP_RE.search(_walkin_sentence(t, m.start(), m.end())):
            continue
        word = m.group(0)
        return ("SOLD OUT", "매진") if word.lower().startswith("sold") else (word, "매진")
    return None


def walkin_from_text(*texts) -> tuple:
    """공식 설명·티켓 정보 문자열 → (status, note_ja, note_ko).

    status: "ok" | "ng" | "unknown". 명확한 근거 문구가 없으면 반드시 unknown.
    """
    raw = "\n".join(str(t) for t in texts if t)
    if not raw.strip():
        return "unknown", "", ""
    t = unicodedata.normalize("NFKC", raw).replace("\r", "\n")
    for rx, nja, nko in _WALKIN_HARD_NG:
        if _walkin_unconditional_hit(t, rx):
            return "ng", nja, nko
    m = _WALKIN_OK_PLUS_RE.search(t)
    if m:
        n = m.group(1).strip(",")
        return "ok", "当日券 +¥%s" % n, "당일권 +¥%s" % n
    m = _WALKIN_OK_YEN_RE.search(t)
    if m:
        n = (m.group(1) or m.group(2) or "").strip(",")
        if n:
            return "ok", "当日券 ¥%s" % n, "당일권 ¥%s" % n
    m = _WALKIN_OK_SLASH_RE.search(t)
    if m:
        n = m.group(1).strip(",")
        return "ok", "当日券 ¥%s" % n, "당일권 ¥%s" % n
    if _WALKIN_OK_ORDER_RE.search(t):
        return "ok", "前売→当日", "당일권 있음"
    if _WALKIN_OK_ADVDOOR_RE.search(t):
        return "ok", "ADV/DOOR", "예매·당일권 있음"
    if _WALKIN_OK_DAYPRICE_RE.search(t):
        return "ok", "当日料金", "당일권 있음"
    if _WALKIN_OK_DAYSALE_RE.search(t) or _walkin_plain_mention(t):
        return "ok", "当日券あり", "당일권 있음"
    weak = _walkin_weak_ng(t)
    if weak:
        return "ng", weak[0], weak[1]
    sold = _walkin_sold_out(t)
    if sold:
        return "ng", sold[0], sold[1]
    return "unknown", "", ""


# --------------------------------------------------------------------------- TicketDive
def ticketdive_venues() -> dict:
    """TicketDive 상세 페이지(공식 티켓 페이지) 표시용 — 이벤트 URL → 확정 필드."""
    return {}


def _td_hm(dt: datetime.datetime) -> str:
    """TicketDive 시각 → 'HH:MM' (00:00 은 시각 미정으로 보고 빈 값)."""
    hm = dt.strftime("%H:%M")
    return hm if hm != "00:00" else ""


# TicketDive 회장명은 도시 표기가 빠진 채 오는 경우가 있다('BananaHall'·'ROCKTOWN'·'FANJ twice').
# 그대로 두면 classify_region_local 이 'other' 로 떨어뜨려 오사카 공연이 걸러진다 —
# 2026-12-26 HABATAKE! IDOL!! Vol.32 @ BananaHall 이 그 예다. 회장 이름 '전체'가 이 표와 같을 때만 osaka
# ('ミュージアムホール' 속 'アムホール', '京都FANJ' 같은 부분 일치·다른 도시는 걸리지 않게 full match).
TD_OSAKA_VENUE_ONLY = re.compile(
    r"^(?:banana\s?hall|バナナホール|rocktown|fanjtwice|fanj twice.*|anima|live house anima|"
    r"music club janus|アムホール|esaka muse|beyond|2nd\s?line|live\s?square 2nd line|"
    r"ナンバーゲート|シアターマーキュリー|サンケイホールブリーゼ|世界館|オリックス劇場|"
    r"soap opera classics-umeda-)$", re.I)


def parse_ticketdive_search(text: str, today: datetime.date, horizon: int, regions=("osaka", "kobe")) -> list:
    """ticketdive.com/search?q=… 의 __NEXT_DATA__(SSR JSON) → rec 목록.

    검색 결과의 시각 필드는 startEventDate = 開場(openVenue), displayStageDate = 開演(startStage).
    (2026-12-26 상세 페이지 8건 대조: DREAMIDOL 09:00/09:30, HABATAKE! IDOL!! Vol.32 16:45/17:05 등
    모두 상세 JSON 의 openVenue/startStage 와 일치). 開演 시각이 없을 때만 startEventDate 를 단일 시각으로 쓴다.
    """
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', text or "", re.S)
    if not m:
        return []
    try:
        doc = json.loads(m.group(1))
        pp = doc["props"]["pageProps"]["__superjsonProps"]["json"]
        events = pp.get("eventList") or []
    except Exception:  # noqa: BLE001
        return []
    out = []
    last = today + datetime.timedelta(days=horizon)
    for e in events:
        try:
            url_key = str(e.get("url") or "").strip()
            # 원문이 NFD 로 오는 제목이 있다('ムゲン・Q・パーク') — 한국어 음역에 결합 문자가 남아
            # 언어 순도 검사를 깨므로 NFC 로 모은다.
            title = _clean(unicodedata.normalize("NFC", str(e.get("title") or "")))
            venue = _clean(unicodedata.normalize("NFC", str(e.get("venueName") or "")))
            if not url_key or not title or not venue:
                continue
            if any(w in venue for w in ("付近", "非公開", "会場詳細", "オンライン")):
                continue
            sd = str(e.get("startEventDate") or "")
            if not sd:
                continue
            dt = datetime.datetime.fromisoformat(sd.replace("Z", "+00:00")).astimezone(JST)
            d = dt.date()
            if d < today or d > last:
                continue
            region = classify_region_local(venue + " " + title)
            if region == "other" and TD_OSAKA_VENUE_ONLY.match(venue.strip()):
                region = "osaka"
            if regions and region not in regions:
                continue
            performers = [unicodedata.normalize("NFC", str(p.get("name") or "")).strip()
                          for p in (e.get("performers") or [])
                          if isinstance(p, dict) and p.get("name")]
            # startEventDate = 開場, displayStageDate = 開演 (같은 날일 때만 開演으로 인정).
            open_hm = _td_hm(dt)
            start_hm = ""
            dd = str(e.get("displayStageDate") or "")
            if dd:
                try:
                    ddt = datetime.datetime.fromisoformat(dd.replace("Z", "+00:00")).astimezone(JST)
                    if ddt.date() == d:
                        start_hm = _td_hm(ddt)
                except ValueError:
                    start_hm = ""
            rec = {
                "source": "ticketdive",
                "date": _iso(d),
                "detailUrl": "https://ticketdive.com/event/%s" % url_key,
                "title": title,
                "venue": venue,
                "startTime": "",
                "lineup": performers[:LINEUP_MAX],
                "ticketLinks": [{"label": "티켓", "url": "https://ticketdive.com/event/%s" % url_key}],
                "region": region,
                "long": True,
                "salesStatus": str(e.get("salesStatus") or ""),
            }
            if start_hm and open_hm and start_hm != open_hm:
                rec["openTime"] = open_hm
                rec["startTime"] = start_hm
                rec["timeText"] = "OPEN %s / START %s" % (open_hm, start_hm)
            elif start_hm:
                rec["startTime"] = start_hm
                rec["timeText"] = "START %s" % start_hm
            elif open_hm:
                # 開演(displayStageDate)이 없는 경우에만 — 기존처럼 startEventDate 를 START 로
                rec["startTime"] = open_hm
                rec["timeText"] = "START %s" % open_hm
            out.append(rec)
        except Exception:  # noqa: BLE001
            continue
    return out


def _td_sale_stage_ids(ti: dict) -> list:
    """ticketInfoList 한 행이 가리키는 stage id 목록(ticketTypes[].stageIds 합집합)."""
    ids = []
    for tt in ti.get("ticketTypes") or []:
        if not isinstance(tt, dict):
            continue
        for sid in tt.get("stageIds") or []:
            if sid and str(sid) not in ids:
                ids.append(str(sid))
    return ids


def _td_stage_refs(ed: dict) -> list:
    """TicketDive eventDetail.stages → [{'id','date','name','open','start','venue'}].

    date 는 JST 開催日(YYYY-MM-DD) — 투어 페이지 한 장에 여러 도시 회차가 섞여 있을 때
    이벤트 날짜로 어느 회차의 티켓인지 가려내는 열쇠다.
    """
    out = []
    for st in (ed.get("stages") or []):
        if not isinstance(st, dict):
            continue
        raw = str(st.get("startStage") or st.get("openVenue") or "")
        date_iso = ""
        if raw:
            try:
                dt = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(JST)
                date_iso = dt.date().isoformat()
            except Exception:  # noqa: BLE001
                date_iso = ""
        out.append({
            "id": str(st.get("id") or ""),
            "date": date_iso,
            "name": str(st.get("stageName") or ""),
            "open": str(st.get("openVenue") or ""),
            "start": str(st.get("startStage") or ""),
            "venue": _clean(str((st.get("venue") or {}).get("name") or "")),
        })
    return out


def _td_sales_from_infos(infos) -> list:
    """TicketDive ticketInfoList → ticketSales(회차마다 라벨·종류·시작~마감 JST).

    회차(stage) 정보도 함께 남긴다 — stageIds·receptionType 은 캐시에서 회차를 고르는 데만 쓰고
    공개 이벤트(ticketSales)에는 내보내지 않는다(_td_public_sale).
    """
    out = []
    seen = set()
    for ti in infos or []:
        if not isinstance(ti, dict):
            continue
        name = _clean(str(ti.get("name") or ""))
        rt = str(ti.get("receptionType") or "")
        start = jst_iso(ti.get("startApply") or "")
        end = jst_iso(ti.get("endApply") or "")
        if not start and not end:
            continue
        kind = ticket_sale_kind(name, rt)
        label_ja = name or {"lottery": "抽選", "first": "先着販売", "general": "一般販売"}.get(kind, "販売")
        stage_ids = _td_sale_stage_ids(ti)
        # 공식 응답의 접수 상태(closed=受付終了, applied=受付中, coming=開始前 …) — 캐시에만 두고 공개하지 않는다.
        reception_status = str(ti.get("status") or "").strip().lower()
        key = (label_ja, start, end, tuple(stage_ids), reception_status)
        if key in seen:
            continue
        seen.add(key)
        out.append({"labelJa": label_ja, "labelKo": ticket_sales_label_ko(label_ja, kind),
                    "kind": kind, "start": start, "end": end, "status": "",
                    "receptionStatus": reception_status,
                    "receptionType": rt, "stageIds": stage_ids})
    out.sort(key=lambda s: (s.get("start") or "9999", s.get("end") or ""))
    return out


_TD_PUBLIC_SALE_KEYS = ("labelJa", "labelKo", "kind", "start", "end", "status")


def _td_public_sale(sale: dict) -> dict:
    """캐시의 판매 회차 → 공개 ticketSales 형식(내부 stageIds·receptionType·receptionStatus 제외).

    공식 접수 상태가 closed(受付終了)면 마감 시각 전이라도 status 를 "closed" 로 싣는다.
    """
    out = {k: sale.get(k, "") for k in _TD_PUBLIC_SALE_KEYS}
    if str(sale.get("receptionStatus") or "").strip().lower() == "closed":
        out["status"] = "closed"
    return out


def _td_sales_for_event(ent: dict, ev: dict) -> list:
    """캐시의 판매 회차 → 이 공연(start~end)의 stage 에 해당하는 회차만.

    TicketDive 투어 페이지 한 장에 여러 도시·날짜 회차가 함께 실리는 경우(예: 東名阪 3도시,
    전국 투어 7도시)가 있어, stage.date(JST) 가 이벤트 날짜 범위와 겹치는 회차의 판매만 남긴다.
    - stage 정보가 없는 옛 캐시, 날짜 매칭 실패, 결과가 비면 필터하지 않고 원본을 그대로 둔다.
    """
    sales = [s for s in (ent.get("ticketSales") or []) if isinstance(s, dict)]
    stages = ent.get("stages") or []
    if not sales or not stages:
        return sales
    start = str(ev.get("start") or "")[:10]
    end = str(ev.get("end") or start)[:10] or start
    if not start:
        return sales
    matched = {str(st.get("id") or "") for st in stages
               if isinstance(st, dict) and st.get("id") and st.get("date")
               and start <= str(st["date"])[:10] <= end}
    if not matched:
        return sales
    picked = []
    for s in sales:
        ids = {str(x) for x in (s.get("stageIds") or []) if x}
        if not ids or (ids & matched):
            picked.append(s)
    return picked or sales


_PRICE_FREE_WORD_RE = re.compile(r"無料|フリー|FREE|0\s*円|[¥￥]\s*0(?![0-9,])", re.I)

_PRICE_NUM_FW = str.maketrans("０１２３４５６７８９，．", "0123456789,.")


def normalize_yen_text(text) -> str:
    """가격 문구의 전각 숫자·전각 쉼표·전각 마침표를 반각으로 맞춘다(가격 해석 전처리)."""
    return str(text or "").translate(_PRICE_NUM_FW)


def yen_number_to_int(raw):
    """가격 숫자 토큰 → 정수 엔. '2,500'·'2500'·'2.000'(마침표 천 단위)·'２，５００' 모두 읽는다. 못 읽으면 None.

    일본 티켓 페이지는 천 단위를 마침표로 쓰기도 한다 — CreAto 공식 '通常：¥2.000' (2026-12-30).
    마침표를 소수점으로 보고 '¥2.000'을 2엔으로 잘라 읽던 버그를 막는다.
    """
    s = str(raw or "").strip().translate(_PRICE_NUM_FW).rstrip(".,")
    if not s:
        return None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s):
        return int(s.replace(".", ""))
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", s):
        return int(s.replace(",", ""))
    if s.isdigit():
        return int(s)
    return None


def _price_text_from_values(values) -> str:
    """실제 가격 숫자 목록 → 공개 price 문구. 최저가 기준, 단일가는 '¥4,500', 복수 가격대는 '¥2,500〜'."""
    vals = sorted({int(v) for v in (values or []) if isinstance(v, int) and not isinstance(v, bool) and v > 0})
    if not vals:
        return ""
    if len(vals) == 1:
        return "¥%s" % "{:,}".format(vals[0])
    return "¥%s〜" % "{:,}".format(vals[0])


def ticketdive_price_text(infos) -> str:
    """TicketDive ticketInfoList[].ticketTypes → 공식 가격 문구(확인 불가면 "" — 빈칸 유지).

    - ticketTypes[].price 가 양의 정수면 그 값을 그대로 쓴다(공식 응답 값).
    - price 가 0 인 티켓은 '予約'처럼 현장결제라 구조화 값이 비어 있다 — 티켓 이름에 적힌
      '一般 ¥1,000 (予約)'·'前方1600円' 같은 공식 표기만 보조로 읽는다(추정 아님).
    - 양의 가격이 하나도 없고 이름이 無料/¥0 를 명시한 경우에만 '無料'.
    - 그 밖에는 빈 문자열 — 가짜·추정 가격을 만들지 않는다.
    """
    prices = []
    free_word = False
    for ti in infos or []:
        if not isinstance(ti, dict):
            continue
        for tt in ti.get("ticketTypes") or []:
            if not isinstance(tt, dict):
                continue
            p = tt.get("price")
            val = None
            if not isinstance(p, bool):
                if isinstance(p, (int, float)) and p > 0:
                    val = int(p)
                elif isinstance(p, str):
                    n = yen_number_to_int(p)
                    if n is None:
                        # '2000.0' 같은 소수 표기(JSON 숫자 문자열) — 소수점 아래가 0이면 정수로 읽는다.
                        try:
                            fv = float(p.replace(",", ""))
                            if fv.is_integer() and fv > 0:
                                n = int(fv)
                        except ValueError:
                            n = None
                    if n and n > 0:
                        val = n
            if val:
                prices.append(val)
                continue
            nm = str(tt.get("name") or "")
            # 티켓 이름의 '一般 ¥1,000'·'前方1600円'·'通常 ¥2.000'(마침표 천 단위) — 공식 표기 그대로 읽는다.
            m = (re.search(r"[¥￥]\s*([0-9０-９][0-9０-９,\.．]*)", nm)
                 or re.search(r"([0-9０-９][0-9０-９,\.．]*)\s*円", nm))
            if m:
                n = yen_number_to_int(m.group(1))
                if n and n > 0:
                    prices.append(n)
                    continue
            if _PRICE_FREE_WORD_RE.search(nm):
                free_word = True
    text = _price_text_from_values(prices)
    if text:
        return text
    return "無料" if free_word else ""


# TIGET 상세 페이지의 券種 목록 — '<h6 class="pg-event__detail__ticket__title">券種名</h6><p>料金3,500 円(＋1Drink)</p>'.
_TIGET_TICKET_BLOCK_RE = re.compile(
    r'pg-event__detail__ticket__title[^>]*>(.*?)</h6>\s*<p[^>]*>(.*?)</p>', re.S)
_TIGET_TICKET_YEN_RE = re.compile(r"([0-9０-９][0-9０-９,\.．]*)\s*円")
# 子ども·学生 할인券種은 '최저 가격'에서 뺀다(一般券 등 다른 券種이 있을 때만).
_TIGET_DISCOUNT_TICKET_RE = re.compile(r"(中学生以下|小学生|未就学|幼児|キッズ|こども|子供|子ども|学割|学生|高校生)")


def tiget_ticket_list_prices(text: str) -> list:
    """TIGET 상세 페이지의 券種별 '料金 N 円' → [(券種名, 엔)].

    JSON-LD offers[].price 는 TIGET システム利用料 220円/枚이 더해진 결제 금액이다
    (3,500円 → 3,720円 · 中学生以下 230円 → 450円). 화면에 보여 줄 공식 料金은
    券種 목록의 額面을 쓴다(2026-12-30 ANIMA LIVE vol.5 ¥450 원인).
    """
    out = []
    for m in _TIGET_TICKET_BLOCK_RE.finditer(text or ""):
        name = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        body = html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))
        pm = _TIGET_TICKET_YEN_RE.search(body)
        if not pm:
            continue
        val = yen_number_to_int(pm.group(1))
        if val and val > 0:
            out.append((name, val))
    return out


def tiget_price_text(offers, ticket_prices=None) -> str:
    """TIGET 공식 가격 문구. 券種 목록(額面)이 있으면 그걸 쓰고, 없으면 JSON-LD offers[].price 로.

    - ticket_prices: tiget_ticket_list_prices() 결과 [(券種名, 엔)]. 中学生以下 같은 할인券種은
      一般券이 함께 있을 때 최저가에서 뺀다(2026-12-30 ANIMA LIVE vol.5 — 中学生以下 230円+220円
      시스템利用料=450円이 최저로 잡혀 '¥450〜' 로 표시되던 문제).
    - offers: offer 가격은 시스템利用料 220円/枚 포함 금액이라 券種 목록이 없는 옛 캐시·샘플에서만 쓴다.
      0(무료·미설정)·비정상 값은 제외, 없으면 "".
    """
    if ticket_prices:
        general = [v for name, v in ticket_prices
                   if isinstance(v, int) and v > 0 and not _TIGET_DISCOUNT_TICKET_RE.search(name or "")]
        if not general:
            general = [v for _name, v in ticket_prices if isinstance(v, int) and v > 0]
        text = _price_text_from_values(general)
        if text:
            return text
    prices = []
    for o in offers or []:
        if not isinstance(o, dict):
            continue
        p = o.get("price")
        if isinstance(p, bool) or p is None:
            continue
        try:
            v = int(float(str(p).replace(",", "")))
        except (TypeError, ValueError):
            continue
        if v > 0:
            prices.append(v)
    return _price_text_from_values(prices)


def fetch_ticketdive_detail(url: str, timeout: int = 20) -> dict:
    """TicketDive 이벤트 상세(__NEXT_DATA__) → 판매 회차(ticketSales)·판매 개시일·당일권 근거·가격."""
    text = http_get_limited(url, timeout=timeout)
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', text, re.S)
    if not m:
        return {}
    try:
        pp = json.loads(m.group(1))["props"]["pageProps"]["__superjsonProps"]["json"]
        ed = pp.get("eventDetail") or {}
    except Exception:  # noqa: BLE001
        return {}
    infos = ed.get("ticketInfoList") or []
    first_starts = []
    detail_text = str((ed.get("event") or {}).get("detail") or "")
    walk_texts = [detail_text]
    for ti in infos:
        if not isinstance(ti, dict):
            continue
        walk_texts.append(str(ti.get("name") or ""))
        walk_texts.append(str(ti.get("detail") or ""))
        for tt in (ti.get("ticketTypes") or []):
            if isinstance(tt, dict):
                walk_texts.append(str(tt.get("name") or ""))
                walk_texts.append(str(tt.get("detail") or ""))
        if str(ti.get("receptionType") or "") != "first":
            continue
        sa = str(ti.get("startApply") or "")
        if sa:
            try:
                dt = datetime.datetime.fromisoformat(sa.replace("Z", "+00:00")).astimezone(JST)
                first_starts.append(dt.date().isoformat())
            except Exception:  # noqa: BLE001
                pass
    sales = _td_sales_from_infos(infos)
    ends = [s["end"] for s in sales if s.get("end")]
    walk_status, walk_ja, walk_ko = walkin_from_text(*walk_texts)
    stages = _td_stage_refs(ed)
    return {
        # saleStart 는 기존 의미 그대로 '일반 선착 판매(receptionType=first) 시작일' — validFrom(Offer.validFrom)용.
        "saleStart": min(first_starts) if first_starts else "",
        "saleStartEarliest": sales[0]["start"] if sales else "",
        "saleEnd": max(ends) if ends else "",
        "ticketSales": sales,
        "walkIn": walk_status,
        "walkInNoteJa": walk_ja,
        "walkInNoteKo": walk_ko,
        "stages": stages,
        "name": _clean(str((ed.get("event") or {}).get("name") or "")),
        # 💰 공식 ticketInfoList[].ticketTypes 의 티켓 가격(양의 price 값만, 없으면 빈칸).
        "priceText": ticketdive_price_text(infos),
        # 🛍️ 공식 이벤트 설명 본문에 실제로 적힌 물판·체키 가격만(티켓 가격 제외).
        "goodsPrices": _goods_prices.extract_goods_prices(detail_text),
    }


def _cache_entry_fresh(ent, now: datetime.datetime, ttl_hours: float) -> bool:
    if not isinstance(ent, dict) or not ent.get("fetchedAt"):
        return False
    try:
        at = datetime.datetime.fromisoformat(str(ent["fetchedAt"]))
        if at.tzinfo is None:
            at = at.replace(tzinfo=JST)
        return (now - at).total_seconds() < ttl_hours * 3600
    except Exception:  # noqa: BLE001
        return False


def apply_ticketdive_enrichment(events: list, today: datetime.date, now: datetime.datetime,
                                cache_path: str, budget: int = 10, ttl_hours: float = 24.0,
                                days: int = 30) -> tuple:
    """TicketDive 링크가 있는 이벤트에 판매 일정(ticketSales)·당일권 근거·판매 개시일을 보강한다.

    - ticketSales: 상세 JSON ticketInfoList 의 모든 회차(先行抽選·一般販売 등) — 시작/마감을 JST 로.
    - ticketSaleStart: 기존과 같이 일반 선착 판매(receptionType=first) 시작일만(추첨 시작일은 쓰지 않는다).
    - walkIn: 공식 설명·티켓 정보의 명확한 문구가 있을 때만 ok/ng, 없으면 unknown.
    - 결과는 cache_path 에 저장해 24시간 재사용(같은 페이지 반복 요청 금지).
    - days: 보강 대상 창(오늘부터 며칠 뒤까지). 호출 측은 포털 수집 창(portal_long_horizon_days,
      오늘~다음 2개월 말일)을 넘긴다 — 30일로 자르면 HABATAKE! IDOL!! Vol.32(2027-01-31,
      36일 뒤)처럼 먼 공연의 실제 판매 개시일이 빠진다.
    """
    try:
        with open(cache_path, encoding="utf-8") as fh:
            cache = json.load(fh)
        if not isinstance(cache, dict):
            cache = {}
    except Exception:  # noqa: BLE001
        cache = {}
    entries = cache.get("entries") if isinstance(cache.get("entries"), dict) else {}
    out = {"enriched": 0, "fetched": 0, "failed": 0, "cached": 0, "budget_left": budget,
           "sales": 0, "walkin_ok": 0, "walkin_ng": 0, "walkin_unknown": 0, "price_set": 0}
    last = today + datetime.timedelta(days=days)
    candidates = []
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "")
        if not start or start < today.isoformat() or start > last.isoformat():
            continue
        url = _ticketdive_url(ev)
        if not url:
            continue
        candidates.append((ev, url))
    todo = []
    todo_urls = set()
    for ev, url in candidates:
        ent = entries.get(url)
        fresh = (_cache_entry_fresh(ent, now, ttl_hours) and isinstance(ent, dict)
                 and "ticketSales" in ent and "goodsPrices" in ent
                 and ent.get("stageAware") is True and ent.get("receptionAware") is True
                 and ent.get("priceAware") is True)
        if not fresh and url not in todo_urls and len(todo) < budget:
            todo_urls.add(url)
            todo.append((ev, url))
        elif fresh or url in todo_urls:
            out["cached"] += 1      # 같은 상세 URL 을 쓰는 다른 회차 이벤트 — 한 번만 받는다
    out["fetched"] = len(todo)

    def _fetch_td(item):
        ev, url = item
        try:
            info = fetch_ticketdive_detail(url, timeout=15)
            ent = {"fetchedAt": now.isoformat(timespec="seconds"),
                   "saleStart": info.get("saleStart") or "",
                   "saleStartEarliest": info.get("saleStartEarliest") or "",
                   "saleEnd": info.get("saleEnd") or "",
                   "ticketSales": info.get("ticketSales") or [],
                   "stages": info.get("stages") or [],
                   "stageAware": True,
                   "receptionAware": True,
                   "walkIn": info.get("walkIn") or "unknown",
                   "walkInNoteJa": info.get("walkInNoteJa") or "",
                   "walkInNoteKo": info.get("walkInNoteKo") or "",
                   "price": info.get("priceText") or "",
                   "priceAware": True,
                   "goodsPrices": info.get("goodsPrices") or []}
            time.sleep(0.5)
            return url, ent, None
        except Exception as exc:  # noqa: BLE001
            return url, None, type(exc).__name__

    # 보강 상세 요청도 ThreadPool(6 · 호스트당 ≤3) — 예산 20건을 순차로 받느라 시간을 끌지 않는다.
    for url, ent, err in map_parallel(_fetch_td, todo, workers=FETCH_WORKERS):
        if err is not None:
            out["failed"] += 1
            # 404·이상 URL 을 매 실행마다 다시 부르지 않도록 실패 기록을 24시간 보관한다.
            entries[url] = {"fetchedAt": now.isoformat(timespec="seconds"), "saleStart": "",
                            "saleStartEarliest": "", "saleEnd": "", "ticketSales": [],
                            "stages": [], "stageAware": True, "receptionAware": True,
                            "walkIn": "unknown", "walkInNoteJa": "", "walkInNoteKo": "",
                            "price": "", "priceAware": True,
                            "error": err}
            continue
        entries[url] = ent

    for ev, url in candidates:
        ent = entries.get(url)
        if not isinstance(ent, dict):
            continue
        applied = False
        sales_all = ent.get("ticketSales") if isinstance(ent.get("ticketSales"), list) else []
        # 🎭 투어 페이지에 섞인 다른 도시 회차는 뺀다 — 이 공연 날짜의 stage 판매만.
        sales = _td_sales_for_event(ent, ev) if sales_all else []
        sale_start = str(ent.get("saleStart") or "")
        if sales and len(sales) != len(sales_all):
            # 회차를 걸러냈으면 판매 개시일도 남은 회차의 선착(first) 시작일로 다시 고른다.
            first_starts = [str(s.get("start") or "")[:10] for s in sales
                            if (s.get("receptionType") == "first" or
                                (not s.get("receptionType") and s.get("kind") == "first"))
                            and s.get("start")]
            if first_starts:
                sale_start = min(first_starts)
        if sale_start and re.match(r"^\d{4}-\d{2}-\d{2}", sale_start):
            ev["ticketSaleStart"] = sale_start[:10]
            applied = True
        if sales:
            ev["ticketSales"] = [_td_public_sale(s) for s in sales]
            applied = True
        ends = [s.get("end") for s in sales if s.get("end")]
        if ends:
            ev["saleEnd"] = max(ends)
        elif ent.get("saleEnd"):
            ev["saleEnd"] = ent["saleEnd"]
        if ent.get("walkIn"):
            ev["walkIn"] = str(ent["walkIn"])
            if ent.get("walkInNoteJa"):
                ev["walkInNoteJa"] = ent["walkInNoteJa"]
            if ent.get("walkInNoteKo"):
                ev["walkInNoteKo"] = ent["walkInNoteKo"]
            applied = True
        # 💰 공식 상세의 티켓 가격은 '빈 price' 에만 채운다 — 수동 패치·다른 소스의 기존 가격은 덮어쓰지 않는다.
        price_text = str(ent.get("price") or "").strip()
        if price_text and not str(ev.get("price") or "").strip():
            ev["price"] = price_text
            out["price_set"] += 1
            applied = True
        gp = ent.get("goodsPrices")
        if isinstance(gp, list) and gp and _goods_prices.attach_goods(ev, gp, source_url=url):
            applied = True
        if applied:
            out["enriched"] += 1
    out["budget_left"] = max(0, budget - out["fetched"])
    for ev, _ in candidates:
        if ev.get("ticketSales"):
            out["sales"] += 1
        w = str(ev.get("walkIn") or "unknown")
        if w == "ok":
            out["walkin_ok"] += 1
        elif w == "ng":
            out["walkin_ng"] += 1
        else:
            out["walkin_unknown"] += 1
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    return out, text


def _ticketdive_url(ev: dict) -> str:
    """이벤트의 TicketDive 상세 URL — 깨진·잘린 URL(…, 공백, 빈 id)은 쓰지 않는다."""
    urls = []
    for l in (ev.get("ticketLinks") or []):
        if isinstance(l, dict) and l.get("url"):
            urls.append(str(l["url"]))
    for k in ("ticketUrl", "ticketURL"):
        if ev.get(k):
            urls.append(str(ev[k]))
    for raw in urls:
        u = raw.strip().split("#")[0].split("?")[0]
        if not u or "…" in u or "..." in u or re.search(r"\s", u):
            continue
        if "ticketdive.com/event/" in u:
            tail = u.split("ticketdive.com/event/", 1)[1].strip("/")
            if tail and re.match(r"^[A-Za-z0-9_\-]+$", tail):
                return u
        if "t-dv.com/" in u:
            tail = u.split("t-dv.com/", 1)[1].strip("/")
            if tail and re.match(r"^[A-Za-z0-9_\-]+$", tail):
                return u
    return ""


# --------------------------------------------------------------------------- TIGET
# TIGET 카드의 場所(도도부현) → 권역. 도쿄는 東京都 + 도쿄 권역(가나가와·사이타마·치바).
TIGET_PLACE_REGION = {"大阪府": "osaka", "兵庫県": "kobe", "東京都": "tokyo",
                      "神奈川県": "tokyo", "埼玉県": "tokyo", "千葉県": "tokyo"}


def parse_tiget_list(text: str, today: datetime.date, horizon: int, regions=("osaka", "kobe")) -> list:
    """tiget.net/events?q[words]=… 카드(서버 렌더 HTML) → rec 목록(회장은 상세에서 채움)."""
    out = []
    last = today + datetime.timedelta(days=horizon)
    for m in re.finditer(r'<a class="c-event-card[^"]*pg-events-index__card" href="/events/(\d+)">(.*?)</a>', text or "", re.S):
        eid, blk = m.group(1), m.group(2)
        try:
            title_m = re.search(r'c-event-card__title">(.*?)</div>', blk, re.S)
            date_m = re.search(r'c-event-card__meta-label">開催</div><div class="c-event-card__meta-value">(.*?)</div>', blk, re.S)
            place_m = re.search(r'c-event-card__meta-label">場所</div><div class="c-event-card__meta-value">(.*?)</div>', blk, re.S)
            perf_m = re.search(r'c-event-card__meta-label">出演</div><div class="c-event-card__meta-value">(.*?)</div>', blk, re.S)
            title = _clean(title_m.group(1)) if title_m else ""
            dtext = _clean(date_m.group(1)) if date_m else ""
            place = _clean(place_m.group(1)) if place_m else ""
            perf = _clean(perf_m.group(1)) if perf_m else ""
            dm = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", dtext)
            if not title or not dm:
                continue
            d = datetime.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            if d < today or d > last:
                continue
            if place:
                # 도쿄 확장(2026-12-27): 東京都(+가나가와·사이타마·치바 = 도쿄 권역)도 받는다.
                if place not in TIGET_PLACE_REGION:
                    continue
                region = TIGET_PLACE_REGION[place]
            else:
                region = classify_region_local(title + " " + perf)
            if regions and region not in regions:
                continue
            out.append({
                "source": "tiget",
                "date": _iso(d),
                "detailUrl": "https://tiget.net/events/%s" % eid,
                "title": title,
                "venue": "",
                "venuePrefecture": place,
                "lineup": [x.strip() for x in perf.split(" / ") if x.strip()][:LINEUP_MAX],
                "region": region,
                "long": True,
                "tigetId": eid,
            })
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_tiget_detail(text: str) -> dict:
    """TIGET 이벤트 상세: JSON-LD Event(회장·시작시각·설명·판매 offer) + 'HH:MM開場 / HH:MM開演'.

    - ticketSales: JSON-LD offers.validFrom(판매 개시)을 한 회차로. 마감 시각은 페이지에 구조화 값이 없다.
    - walkIn: 공식 이벤트 설명(JSON-LD description)의 명례한 문구만. 없으면 unknown.
      (페이지 전체 텍스트는 다른 이벤트 사이드바가 섞이므로 설명만 본다.)
    """
    out = {}
    ld_desc = ""
    offers = []
    for m in re.finditer(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', text or "", re.S):
        try:
            doc = json.loads(m.group(1), strict=False)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(doc, dict) and doc.get("@type") == "Event":
            loc = doc.get("location") or {}
            out["title"] = _clean(str(doc.get("name") or ""))
            out["venue"] = _clean(str(loc.get("name") or "")) if isinstance(loc, dict) else ""
            out["startDate"] = str(doc.get("startDate") or "")
            ld_desc = html.unescape(str(doc.get("description") or ""))
            off = doc.get("offers")
            offers = off if isinstance(off, list) else ([off] if isinstance(off, dict) else [])
            break
    t = _clean(text)
    om = re.search(r"(\d{1,2}):(\d{2})\s*開場\s*/?\s*(\d{1,2}):(\d{2})\s*開演", t)
    if om:
        out["openTime"] = "%02d:%s" % (int(om.group(1)), om.group(2))
        out["startTime"] = "%02d:%s" % (int(om.group(3)), om.group(4))
    else:
        om2 = re.search(r"(\d{1,2}):(\d{2})\s*開演", t)
        if om2:
            out["startTime"] = "%02d:%s" % (int(om2.group(1)), om2.group(2))
    starts = []
    sold_n = 0
    for o in offers:
        if not isinstance(o, dict):
            continue
        vf = jst_iso(o.get("validFrom") or "")
        if vf:
            starts.append(vf)
        if "soldout" in str(o.get("availability") or "").lower().replace("http://schema.org/", ""):
            sold_n += 1
    sales = []
    if starts:
        start = min(starts)
        sales.append({"labelJa": "チケット販売", "labelKo": "티켓 판매", "kind": "general",
                      "start": start, "end": "", "status": ""})
        out["ticketSaleStart"] = start[:10]
    out["ticketSales"] = sales
    walk = walkin_from_text(ld_desc)
    if walk[0] == "unknown" and offers and sold_n and sold_n == sum(1 for o in offers if isinstance(o, dict)):
        walk = ("ng", "完売", "매진")
    out["walkIn"], out["walkInNoteJa"], out["walkInNoteKo"] = walk
    # 💰 공식 가격 — 券種 목록의 額面(料金 N 円) 우선, 없으면 JSON-LD offers[].price.
    out["priceText"] = tiget_price_text(offers, tiget_ticket_list_prices(text))
    # 🛍️ 공식 이벤트 설명(JSON-LD description)에 적힌 물판·체키 가격만.
    out["goodsPrices"] = _goods_prices.extract_goods_prices(ld_desc)
    return out


def _tiget_url(ev: dict) -> str:
    urls = []
    for l in (ev.get("ticketLinks") or []):
        if isinstance(l, dict) and l.get("url"):
            urls.append(str(l["url"]))
    for k in ("ticketUrl", "ticketURL", "detailUrl"):
        if ev.get(k):
            urls.append(str(ev[k]))
    for u in urls:
        m = re.search(r"https?://tiget\.net/events/(\d+)", u)
        if m:
            return "https://tiget.net/events/%s" % m.group(1)
    return ""


def apply_tiget_enrichment(events: list, today: datetime.date, now: datetime.datetime,
                           cache_path: str, budget: int = 12, ttl_hours: float = 24.0,
                           days: int = 120) -> tuple:
    """TIGET 링크가 있는 이벤트에 판매 일정(ticketSales)·당일권 근거·판매 개시일을 보강한다.

    - TIGET 상세 JSON-LD offers.validFrom(판매 개시)·Event.description(당일권 문구)만 사용.
    - 24시간 TTL 캐시(cache_path)로 재사용, 회당 budget 건까지만 새로 요청.
    """
    try:
        with open(cache_path, encoding="utf-8") as fh:
            cache = json.load(fh)
        if not isinstance(cache, dict):
            cache = {}
    except Exception:  # noqa: BLE001
        cache = {}
    entries = cache.get("entries") if isinstance(cache.get("entries"), dict) else {}
    out = {"enriched": 0, "fetched": 0, "failed": 0, "cached": 0, "budget_left": budget,
           "sales": 0, "walkin_ok": 0, "walkin_ng": 0, "walkin_unknown": 0, "price_set": 0}
    last = today + datetime.timedelta(days=days)
    candidates = []
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "")
        if not start or start < today.isoformat() or start > last.isoformat():
            continue
        url = _tiget_url(ev)
        if not url:
            continue
        candidates.append((ev, url))
    todo = []
    todo_urls = set()
    for ev, url in candidates:
        ent = entries.get(url)
        fresh = (_cache_entry_fresh(ent, now, ttl_hours) and isinstance(ent, dict)
                 and "ticketSales" in ent and "goodsPrices" in ent
                 and ent.get("priceAware") is True)
        if not fresh and url not in todo_urls and len(todo) < budget:
            todo_urls.add(url)
            todo.append((ev, url))
        elif fresh or url in todo_urls:
            out["cached"] += 1      # 같은 상세 URL 을 쓰는 이벤트 — 한 번만 받는다
    out["fetched"] = len(todo)

    def _fetch_tg(item):
        ev, url = item
        try:
            info = parse_tiget_detail(http_get_limited(url, timeout=20))
            time.sleep(0.5)
            return url, {"fetchedAt": now.isoformat(timespec="seconds"),
                         "ticketSales": info.get("ticketSales") or [],
                         "ticketSaleStart": info.get("ticketSaleStart") or "",
                         "walkIn": info.get("walkIn") or "unknown",
                         "walkInNoteJa": info.get("walkInNoteJa") or "",
                         "walkInNoteKo": info.get("walkInNoteKo") or "",
                         "price": info.get("priceText") or "",
                         "priceAware": True,
                         "goodsPrices": info.get("goodsPrices") or []}, None
        except Exception as exc:  # noqa: BLE001
            return url, None, type(exc).__name__

    for url, ent, err in map_parallel(_fetch_tg, todo, workers=FETCH_WORKERS):
        if err is not None:
            out["failed"] += 1
            continue
        entries[url] = ent

    for ev, url in candidates:
        ent = entries.get(url)
        if not isinstance(ent, dict):
            continue
        applied = False
        sales = ent.get("ticketSales")
        if isinstance(sales, list) and sales:
            ev["ticketSales"] = [dict(s) for s in sales if isinstance(s, dict)]
            ends = [s.get("end") for s in ev["ticketSales"] if s.get("end")]
            if ends:
                ev["saleEnd"] = max(ends)
            applied = True
        if ent.get("ticketSaleStart") and re.match(r"^\d{4}-\d{2}-\d{2}", str(ent["ticketSaleStart"])):
            ev["ticketSaleStart"] = str(ent["ticketSaleStart"])[:10]
            applied = True
        if ent.get("walkIn"):
            ev["walkIn"] = str(ent["walkIn"])
            if ent.get("walkInNoteJa"):
                ev["walkInNoteJa"] = ent["walkInNoteJa"]
            if ent.get("walkInNoteKo"):
                ev["walkInNoteKo"] = ent["walkInNoteKo"]
            applied = True
        # 💰 공식 상세의 가격은 '빈 price' 에만 — 수동 패치·기존 값은 덮어쓰지 않는다.
        price_text = str(ent.get("price") or "").strip()
        if price_text and not str(ev.get("price") or "").strip():
            ev["price"] = price_text
            out["price_set"] += 1
            applied = True
        gp = ent.get("goodsPrices")
        if isinstance(gp, list) and gp and _goods_prices.attach_goods(ev, gp, source_url=url):
            applied = True
        if applied:
            out["enriched"] += 1
    out["budget_left"] = max(0, budget - out["fetched"])
    for ev, _ in candidates:
        if ev.get("ticketSales"):
            out["sales"] += 1
        w = str(ev.get("walkIn") or "unknown")
        if w == "ok":
            out["walkin_ok"] += 1
        elif w == "ng":
            out["walkin_ng"] += 1
        else:
            out["walkin_unknown"] += 1
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    return out, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


# --------------------------------------------------------------------------- 회장 공식 스케줄
def parse_gorilla_month(text: str, y: int, m: int) -> list:
    out = []
    for m_ in re.finditer(r'<li id="post-(\d+)"[^>]*article-schedule_lists__item[^>]*>(.*?)(?=<li id="post-|</ul>|\Z)', text or "", re.S):
        pid, blk = m_.group(1), m_.group(2)
        try:
            dm = re.search(r'<time class="date">\s*(\d{4})\.(\d{1,2})\.(\d{1,2})', blk)
            tm = re.search(r'<h3 class="post_title">\s*<a href="([^"]+)">(.*?)</a>', blk, re.S)
            if not dm or not tm:
                continue
            d = datetime.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            href = html.unescape(tm.group(1))
            inner = tm.group(2)
            span = re.search(r"<span>(.*?)</span>", inner, re.S)
            lineup = [x.strip() for x in _clean(span.group(1)).split(" / ") if x.strip()] if span else []
            title = _clean(re.sub(r"<span>.*?</span>", "", inner, flags=re.S))
            open_t = start_t = ""
            om = re.search(r'<dt[^>]*>OPEN</dt>\s*<dd[^>]*>([^<]+)</dd>', blk)
            sm = re.search(r'<dt[^>]*>START</dt>\s*<dd[^>]*>([^<]+)</dd>', blk)
            if om:
                open_t = _hhmm(om.group(1))
            if sm:
                start_t = _hhmm(sm.group(1))
            out.append({"source": "gorilla", "date": _iso(d), "detailUrl": href, "title": title,
                        "venue": "GORILLA HALL OSAKA", "openTime": open_t, "startTime": start_t,
                        "lineup": lineup[:LINEUP_MAX], "region": "osaka", "long": True, "_text": _clean(blk)})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_zepp_month(text: str, venue: str, source: str = "zepp") -> list:
    out = []
    blocks = re.split(r'(?=<a class="sch-content[^"]*" href=)', text or "")
    for blk in blocks:
        if not blk.startswith('<a class="sch-content'):
            continue
        try:
            hm = re.match(r'<a class="sch-content[^"]*" href="([^"]+)"', blk)
            if not hm:
                continue
            href = html.unescape(hm.group(1))
            ym = re.search(r'sch-content-date__year">\s*(\d{4})', blk)
            mm = re.search(r'sch-content-date__month">\s*(\d{1,2})\.(\d{1,2})', blk)
            if not ym or not mm:
                continue
            d = datetime.date(int(ym.group(1)), int(mm.group(1)), int(mm.group(2)))
            perf_m = re.search(r'sch-content-text__performer">(.*?)</h2>', blk, re.S)
            ttl_m = re.search(r'sch-content-text__ttl">(.*?)</h3>', blk, re.S)
            performer = _clean(perf_m.group(1)) if perf_m else ""
            title = _clean(ttl_m.group(1)) if ttl_m else ""
            full_title = (performer + " — " + title).strip(" —") if performer and title and performer != title else (title or performer)
            if not full_title:
                continue
            opens = re.findall(r'sch-content-text-date__open">\s*([\d:]+)', blk)
            starts = re.findall(r'sch-content-text-date__start">\s*([\d:]+)', blk)
            out.append({"source": source, "date": _iso(d), "detailUrl": href, "title": full_title,
                        "venue": venue, "openTime": _hhmm(opens[0]) if opens else "",
                        "startTime": _hhmm(starts[0]) if starts else "",
                        "lineup": [performer] if performer else [], "region": "osaka", "long": True,
                        "_text": _clean(blk)})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_namba_hatch(text: str, y: int, m: int) -> list:
    out = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", text or "", re.S):
        try:
            dm = re.search(r"<th>\s*(\d{1,2})/(\d{1,2})<br>", tr)
            if not dm:
                continue
            d = datetime.date(y, int(dm.group(1)), int(dm.group(2)))
            am = re.search(r'eventArtist">(.*?)</div>', tr, re.S)
            tm = re.search(r'eventTitle">(.*?)</div>', tr, re.S)
            artist = _clean(am.group(1)) if am else ""
            title = _clean(tm.group(1)) if tm else ""
            full = (artist + " " + title).strip() if artist and title and artist != title else (artist or title)
            if not full or full in ("FC公演", "PRIVATE"):
                continue
            om = re.search(r"eventOpen\">(.*?)</div>", tr, re.S)
            otext = _clean(om.group(1)) if om else ""
            op = _hhmm(re.search(r"([\d:]+)\s*Open", otext).group(1)) if re.search(r"([\d:]+)\s*Open", otext) else ""
            st = _hhmm(re.search(r"([\d:]+)\s*Start", otext).group(1)) if re.search(r"([\d:]+)\s*Start", otext) else ""
            adv = re.search(r'eventAdvance">(.*?)</div>', tr, re.S)
            out.append({"source": "namba_hatch", "date": _iso(d),
                        "detailUrl": "https://www.namba-hatch.com/schedule.php",
                        "title": full, "venue": "なんばHatch", "openTime": op, "startTime": st,
                        "lineup": [], "region": "osaka", "long": True,
                        "_text": _clean(tr) + (" " + _clean(adv.group(1)) if adv else "")})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_sunhall(text: str) -> list:
    out = []
    for art in re.findall(r'<article id="post-\d+"[^>]*itemtype="http://schema\.org/Event"[^>]*>(.*?)</article>', text or "", re.S):
        try:
            ym = re.search(r'yaer_text">(\d{4})</span>', art)
            md = re.search(r'month_text">(\d{1,2})/(\d{1,2})</span>', art)
            tm = re.search(r'<h1 class="entry-title[^"]*">\s*<a href="([^"]+)"[^>]*>(.*?)</a>', art, re.S)
            if not ym or not md or not tm:
                continue
            title = _clean(tm.group(2)) or _clean(html.unescape(tm.group(1)).split("/")[-2])
            if "ホールレンタル" in title or "レンタル" in title:
                continue
            d = datetime.date(int(ym.group(1)), int(md.group(1)), int(md.group(2)))
            txt = _clean(art)
            op = st = ""
            om = re.search(r"(?:開場|OPEN)\s*[:：]?\s*(\d{1,2}:\d{2})", txt, re.I)
            sm = re.search(r"(?:開演|START)\s*[:：]?\s*(\d{1,2}:\d{2})", txt, re.I)
            if om:
                op = _hhmm(om.group(1))
            if sm:
                st = _hhmm(sm.group(1))
            out.append({"source": "sunhall", "date": _iso(d), "detailUrl": html.unescape(tm.group(1)),
                        "title": title, "venue": "心斎橋SUNHALL", "openTime": op, "startTime": st,
                        "lineup": [], "region": "osaka", "long": True, "_text": txt})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_esaka_muse(text: str, y: int, m: int, venue: str = "ESAKA MUSE",
                     base_url: str = "https://www.muse-live.com/esaka/schedule.html",
                     source: str = "esaka_muse", region: str = "osaka") -> list:
    out = []
    for blk in re.split(r'(?=<div class="schedule")', text or ""):
        if not blk.startswith('<div class="schedule'):
            continue
        try:
            dm = re.search(r'<p class="day">\s*(\d{1,2})', blk)
            if not dm:
                continue
            d = datetime.date(y, m, int(dm.group(1)))
            hm = re.search(r"<h3>(.*?)</h3>", blk, re.S)
            if not hm:
                continue
            title = _clean(hm.group(1))
            hm4 = re.search(r"<h4>(.*?)</h4>", blk, re.S)
            lineup = [x.strip() for x in _clean(hm4.group(1)).split(" / ") if x.strip()] if hm4 else []
            pm = re.search(r"<p>(.*?)</p>", blk, re.S)
            ptxt = _clean(pm.group(1)) if pm else ""
            op = st = ""
            om = re.search(r"open[：:]\s*(\d{1,2}:\d{2})", ptxt, re.I)
            sm = re.search(r"start[：:]\s*(\d{1,2}:\d{2})", ptxt, re.I)
            if om:
                op = _hhmm(om.group(1))
            if sm:
                st = _hhmm(sm.group(1))
            out.append({"source": source, "date": _iso(d),
                        "detailUrl": "%s?year=%d&month=%02d" % (base_url, y, m),
                        "title": title, "venue": venue, "openTime": op, "startTime": st,
                        "lineup": lineup[:LINEUP_MAX], "region": region, "long": True, "_text": title + " " + " / ".join(lineup) + " " + ptxt})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_kobe_world(text: str, y: int, m: int) -> list:
    """神戸ワールド記念ホール 월별 이벤트 캘린더(ul>li) → rec. 음악·아이돌 키워드만 나중에 거른다."""
    out = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", text or "", re.S):
        try:
            first = re.search(r"<span[^>]*>(.*?)</span>", li, re.S)
            if not first:
                continue
            name = _clean(first.group(1))
            rest_html = li[first.end():]
            if not name or "イベント名" in name:
                continue
            rest = _clean(rest_html)
            dm = re.search(r"(\d{1,2})月(\d{1,2})日", rest)
            if not dm:
                continue
            d = datetime.date(y, int(dm.group(1)), int(dm.group(2)))
            sm = re.search(r"(\d{1,2}):(\d{2})\s*～", rest)
            out.append({"source": "kobe_world", "date": _iso(d),
                        "detailUrl": "https://www.kobe-spokyo.jp/world-kobe/cal_event?ym=%04d%02d" % (y, m),
                        "title": name, "venue": "神戸ワールド記念ホール",
                        "openTime": "", "startTime": ("%02d:%s" % (int(sm.group(1)), sm.group(2))) if sm else "",
                        "lineup": [], "region": "kobe", "long": True, "_text": name + " " + rest})
        except Exception:  # noqa: BLE001
            continue
    return out


# --------------------------------------------------------------------------- region helper
# 도쿄 확장(2026-12-27): 간사이 규칙 뒤에 이어지는 도쿄 권역 규칙 — 도쿄 23구·요코하마·사이타마·치바.
# 로마자 회장명(SHIBUYA DESEO·Zirco Tokyo·Spotify O-EAST 등)도 도쿄로 잡는다.
_REGION_RULES = (
    ("kobe", re.compile(r"神戸|三宮|元町|灘区|六甲|ポートアイランド|芦屋|西宮|尼崎")),
    ("osaka", re.compile(r"大阪|梅田|心斎橋|難波|なんば|アメ村|アメリカ村|堺|天王寺|本町|中崎|江坂|北堀江|京セラ|枚方|東大阪|阿倍野|西九条|弁天町|福島|十三|淡路|大正|南堀江|日本橋|恵美須|動物園前|天下茶屋|吹田|豊中|谷町|長堀|四ツ橋|淀屋橋|天満|扇町|ドーム前|守口|門真|八尾|高槻|茨木|寝屋川|交野|堺筋|OSAKA|Namba|Bayside|SUNHALL|amHALL|Panhead|CLAPPER|SHOVEL|VARON|Zeela|BANGBOO|SOMALI|CONPASS|ODYSSEY")),
    ("tokyo", re.compile(
        r"東京|渋谷|新宿|池袋|下北沢|秋葉原|上野|品川|代官山|中野|高円寺|吉祥寺|横浜|川崎|幕張|"
        r"恵比寿|五反田|六本木|目黒|赤坂|神田|水道橋|後楽園|高田馬場|新大久保|代々木|原宿|表参道|青山|"
        r"麻布|広尾|大崎|田町|浜松町|新橋|有楽町|銀座|御徒町|鶯谷|日暮里|田端|駒込|巣鴨|大塚|北千住|赤羽|"
        r"王子|板橋|練馬|阿佐ヶ谷|荻窪|三軒茶屋|初台|幡ヶ谷|笹塚|経堂|豪徳寺|自由が丘|田園調布|大井町|大森|"
        r"蒲田|平和島|白金高輪|高輪|市ヶ谷|飯田橋|九段下|神保町|御茶ノ水|四ツ谷|目白|要町|千川|両国|錦糸町|"
        r"浅草|押上|蔵前|有明|豊洲|お台場|新横浜|桜木町|関内|武蔵小杉|溝の口|二子玉川|大宮|浦和|さいたま|"
        r"船橋|千葉|所沢|町田|八王子|立川|調布|府中|国分寺|三鷹|武蔵野|"
        r"(?i:shibuya|shinjuku|ikebukuro|akihabara|shimokitazawa|ebisu|gotanda|roppongi|meguro|shinagawa|"
        r"ueno|nakano|koenji|kichijoji|yokohama|kawasaki|makuhari|tokyo|o-east|o-west|o-crest|o-nest|"
        r"zirco|creato|deseo|re:?\s?voice|harevutai|twinbox|duo music exchange|selene|"
        r"deepa|seata|vampkin|akiba|shangri|starlounge|star\s*lounge|hearts|marz|grit|goodman)")),
)


def classify_region_local(text: str) -> str:
    t = text or ""
    for region, rx in _REGION_RULES:
        if rx.search(t):
            return region
    return "other"


# --------------------------------------------------------------------------- LivePocket (livepocket.jp)
# 2026-12-25 프로브에서 메인 사이트 `livepocket.jp/event/search` SSR HTML 카드와
# 상세 `/e/{id}` JSON-LD Event 가 Python GET 으로 읽히는 것을 확인했다(t.livepocket.jp 는 403).
# - l_cat=ファン・アイドル 에는 팬미팅·撮影会·トークショー·온라인/チェキ会 등 라이브가 아닌 것도
#   섞여 있어 is_livepocket_idol 로 라이브/공연만 남긴다.
# - 상세 JSON-LD 의 가격·판매원·회장은 24h TTL 캐시 + 회당 예산으로만 요청한다.
LP_SEARCH_URL = ("https://livepocket.jp/event/search?l_cat=%s&pref=%s&sort=1&page=%d")
# 팬 접촉형 키워드 검색 — word 파라미터(2026-12-26 확인: word=特典会&l_cat=ファン・アイドル&pref=大阪府 가 동작).
# 주의: word 검색은 pref 지정이 무시돼 다른 도도시가 섎이는 경우가 있어 수집 때 venuePrefecture 를 대조한다.
LP_WORD_SEARCH_URL = ("https://livepocket.jp/event/search?l_cat=%s&word=%s&pref=%s&sort=1&page=1")
LP_CATEGORY = "ファン・アイドル"
LP_PREFS = (("大阪府", "osaka"), ("兵庫県", "kobe"), ("京都府", "other"), ("東京都", "tokyo"))
LP_PAGE_SIZE = 20
LP_MAX_PAGES = 12
# 도쿄는 ファン・アイドル 1,058건(53페이지)이라 오늘 날짜까지 내려가는 데 ~45페이지가 필요하다(2026-12-27 실측).
LP_MAX_PAGES_TOKYO = 48
LP_DETAIL_BUDGET = 60
# 도쿄 상세(가격·개장/개연 시각·판매 일정) — 2026-12-27 2차 대확장: 도쿄 고유 397건 전면 개방.
# 캐시(24h TTL)가 없는 레코드만 받으므로 매 회차 새로 생긴 공연만 요청한다(병렬 6·호스트 ≤3).
LP_DETAIL_BUDGET_TOKYO = 397
LP_CACHE_REL = os.path.join("data", "idol_livepocket_cache.json")
_LP_PREF_REGION = {"大阪府": "osaka", "兵庫県": "kobe", "京都府": "other",
                   "東京都": "tokyo", "神奈川県": "tokyo", "埼玉県": "tokyo", "千葉県": "tokyo"}
_LP_LIVE_KW = re.compile(
    r"ライブ|LIVE|Live|live|公演|ワンマン|ONE[-\s]?MAN|生誕|BIRTHDAY|バースデー|対バン|フェス|ふぇす|"
    r"フェスティバル|FES|定期公演|リリースイベント|ミニライブ|お披露目|卒業|単独|ツアー|TOUR|"
    r"Tour|tour|サーキット|ステージ|CONCERT|コンサート|Luminare|5man|祭|無銭|IDOL|Idol|idol"
)
# 라이브가 아닌 것이 확실한 것(굿즈·사진집·撮影会·체키·토크쇼 등) — 라이브 단어가 있어도 뺀다.
_LP_HARD_NOISE = re.compile(
    r"撮影会|チェキ会|チェキパ|POP\s*UP|ポップアップ|POPUP|グッズ販売|Tシャツ|パーカー|物販|写真集|"
    r"カレンダー|お渡し会|サイン会|コラボ|アクスタ|ブロマイド|生写真|握手会|トークショー|トークライブ|"
    r"トークイベント"
)
# 팬미팅·오프회·토크·온라인·파티 등 — 라이브 표기가 함께 있을 때만 남긴다.
_LP_SOFT_NOISE = re.compile(
    r"チェキ|ファンミ|オフ会|トーク|お話し会|オンライン|配信|zoom|忘年会|新年会|パーティー|PARTY|"
    r"Party|party|喫茶|チンチロ|乾杯|1on1|1対1|モデル|お正月|カウントダウン|成人式|発売記念|"
    r"交流会|飲み会|食事会|サイン|プレゼント|お年玉|生配信", re.I)


def is_livepocket_idol(rec: dict, matcher: dict) -> bool:
    """LivePocket 카드가 '진짜 라이브/공연' 인지.

    - 굿즈·撮影会·체키·토크쇼 등은 제외(단 라이브 단어가 있으면 라이브로 본다).
    - ライブ/フェス/対バン/ワンマン/生誕祭/リリースイベント/ミニライブ/公演 등 라이브 키워드.
    - 또는 출연진(target_type=idol 팀 DB) 정확 일치. (제목 부분 일치는 일본어 팀명 4자 이상만)
    """
    title = str(rec.get("title") or "")
    if _LP_HARD_NOISE.search(title):
        return False
    lineup = rec.get("lineup") or []
    text = title + " " + " ".join(str(x) for x in lineup)
    if is_non_idol_band_text(text):
        return False
    if _LP_LIVE_KW.search(title):
        return True
    if _LP_SOFT_NOISE.search(title):
        return False
    if _team_norm_hit(lineup, matcher):
        return True
    for nm in (matcher or {}).get("ja") or []:
        if nm and nm in text:
            return True
    return False


def _lp_card_records(text: str) -> list:
    """LivePocket 검색 HTML 의 이벤트 카드(ul.event-card-list) → 원시 카드 목록.

    페이지 아래 '관련 이벤트'(event-card--sp-column)는 ul 밖이라 읽지 않는다.
    """
    src = text or ""
    i = src.find('<ul class="event-card-list">')
    if i >= 0:
        j = src.find("</ul>", i)
        if j > i:
            src = src[i:j]
    out = []
    for m in re.finditer(r'<a class="event-card[^"]*"[^>]*href="/e/([A-Za-z0-9_\-]+)"[^>]*>(.*?)</a>', src, re.S):
        eid, blk = m.group(1), m.group(2)
        try:
            tm = re.search(r'<h3 class="event-card__title">(.*?)</h3>', blk, re.S)
            title = _clean(tm.group(1)) if tm else ""
            dm = re.search(r'<p class="event-card__text event-card__text--date">(.*?)</p>', blk, re.S)
            dtext = _clean(dm.group(1)) if dm else ""
            dates = re.findall(r"(\d{4})年(\d{1,2})月(\d{1,2})日", dtext)
            if not title or not dates:
                continue
            d0 = "%04d-%02d-%02d" % (int(dates[0][0]), int(dates[0][1]), int(dates[0][2]))
            d1 = ("%04d-%02d-%02d" % (int(dates[-1][0]), int(dates[-1][1]), int(dates[-1][2]))
                  if len(dates) > 1 else d0)
            tim = re.search(r'<span class="event-card__time">時間</span>(.*?)</p>', blk, re.S)
            start_t = _hhmm(_clean(tim.group(1))) if tim else ""
            vm = re.search(r'<span class="event-card__place">会場</span>(.*?)</p>', blk, re.S)
            vtxt = _clean(vm.group(1)) if vm else ""
            pref = ""
            # 도도부현 표기 — 도쿄 카드에는 'BAZZ Live 渋谷 (東京都)（東京都）'처럼 괄호가 겹쳐 붙는다.
            # 목록 밖의 도(愛知県 등)도 pref 로 잡아 두어야 요청 권역(tokyo)으로 잘못 물리지 않는다.
            for _ in range(2):
                pm = re.search(r"[（(]([^\s（）()]{1,4}?(?:都|道|府|県))[）)]\s*$", vtxt)
                if not pm:
                    break
                pref = pref or pm.group(1)
                vtxt = vtxt[:pm.start()].strip()
            cm = re.search(r'<span class="event-card__cast">出演者</span>(.*?)</p>', blk, re.S)
            lineup = [x.strip() for x in _clean(cm.group(1)).split(" / ") if x.strip()] if cm else []
            gmatch = re.search(r'event-card__tag">(.*?)</span>', blk, re.S)
            tag = _clean(gmatch.group(1)) if gmatch else ""
            out.append({"lpId": eid, "title": title, "date": d0, "endDate": d1,
                        "startTime": start_t, "venue": vtxt, "pref": pref,
                        "lineup": lineup[:LINEUP_MAX], "tag": tag})
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_livepocket_search(text: str, today: datetime.date, horizon: int,
                            region: str = "osaka") -> list:
    """LivePocket 검색 페이지 → rec 목록(오늘~horizon 일 필터)."""
    last = (today + datetime.timedelta(days=horizon)).isoformat()
    out = []
    for c in _lp_card_records(text):
        d = c.get("date") or ""
        if not d or d < today.isoformat() or d > last:
            continue
        # 요청한 도도부현 pref 가 카드에 적혀 있으면 그 값으로 권역을 정한다(愛知県 등 다른 도는 other → regions 밖).
        # pref 표기가 없는 카드만 요청 권역(region)으로 물려준다.
        if c.get("pref"):
            preg = _LP_PREF_REGION.get(c.get("pref") or "", "other")
        else:
            preg = region or "other"
        out.append({
            "source": "livepocket",
            "date": d,
            "detailUrl": "https://livepocket.jp/e/%s" % c["lpId"],
            "title": c["title"],
            "venue": c.get("venue") or "",
            "venuePrefecture": c.get("pref") or "",
            "startTime": c.get("startTime") or "",
            "lineup": c.get("lineup") or [],
            "region": preg,
            "long": True,
            "lpId": c["lpId"],
        })
    return out


def livepocket_page_state(text: str) -> tuple:
    """검색 페이지의 (카드 수, 가장 이른 공연 날짜). sort=1(開催日が新しい順)라
    이 값이 오늘보다 이르면 다음 페이지는 전부 과거다."""
    cards = _lp_card_records(text)
    dates = [c["date"] for c in cards if c.get("date")]
    return len(cards), (min(dates) if dates else "")


def collect_livepocket_tokyo(pref: str, today: datetime.date, long_horizon: int,
                             st: dict, matcher: dict) -> list:
    """LivePocket 도쿄(pref=東京都) ファン・アイドル 검색 — sort=1 은 *먼 날짜 → 가까운 날짜* 라
    도쿄(1,058건 · 53페이지)은 1페이지가 2027-11, 오늘 날짜는 ~45페이지다(2026-12-27 실측).

    앞에서부터 48페이지를 다 읽으면 ~90초가 들지만, 지평선(오늘~오늘+long_horizon일) 안 카드는
    페이지 36~46 구간에만 있다. 이진 탐색(≤6회)으로 '가장 이른 카드가 지평선 안으로 들어오는
    첫 페이지'를 찾아 거기서부터 오늘 날짜에 닿을 때까지만 읽는다(요청 ~17회).
    """
    import urllib.parse as _up
    last_iso = (today + datetime.timedelta(days=long_horizon)).isoformat()
    today_iso = today.isoformat()
    out = []

    def _fetch(page):
        """(text|None, error_name|None) — 스레드에서 불러도 안전하게 통계는 메인 스레드에서 모은다."""
        url = LP_SEARCH_URL % (_up.quote(LP_CATEGORY), _up.quote(pref), page)
        try:
            text = http_get_limited(url, timeout=20)
        except Exception as exc:  # noqa: BLE001
            time.sleep(0.2)
            return None, type(exc).__name__
        time.sleep(0.4)
        return text, None

    def _note(page, err):
        if err:
            st["pages_failed"] += 1
            st.setdefault("errors", []).append("livepocket %s p%d %s" % (pref, page, err))
        else:
            st["pages_ok"] += 1

    lo, hi, start = 1, LP_MAX_PAGES_TOKYO, None
    while lo <= hi:
        mid = (lo + hi) // 2
        text, err = _fetch(mid)
        _note(mid, err)
        if text is None:
            return out
        n_cards, mind = livepocket_page_state(text)
        st["records"] += n_cards
        if n_cards <= 0 or (mind and mind > last_iso):
            lo = mid + 1      # 이 페이지는 전부 지평선보다 먼 날짜 → 더 뒤(가까운 날짜)로
        else:
            start = mid
            hi = mid - 1
    if start is None:
        return out
    # 지평선 안 구간 — 페이지 3장씩 동시에 받아(스레드 3) 오늘 날짜에 닿으면 멈춘다.
    from concurrent.futures import ThreadPoolExecutor
    page = start
    with ThreadPoolExecutor(max_workers=3) as pool:
        while page <= LP_MAX_PAGES_TOKYO:
            chunk = list(range(page, min(page + 3, LP_MAX_PAGES_TOKYO + 1)))
            results = list(pool.map(_fetch, chunk))
            for pg, (_text, err) in zip(chunk, results):
                _note(pg, err)
            stop = False
            for pg, (text, _err) in zip(chunk, results):
                if text is None:
                    continue
                n_cards, mind = livepocket_page_state(text)
                st["records"] += n_cards
                for r in parse_livepocket_search(text, today, long_horizon, "tokyo"):
                    if is_livepocket_idol(r, matcher):
                        out.append(r)
                        st["kept"] += 1
                if n_cards < LP_PAGE_SIZE or (mind and mind < today_iso):
                    stop = True
                    break
            if stop:
                break
            page += 3
    return out


def parse_livepocket_detail(text: str) -> dict:
    """LivePocket 상세 `/e/{id}` → JSON-LD Event(정확히 있는 값만) + 공개 시간 표기."""
    out = {}
    for m in re.finditer(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', text or "", re.S):
        try:
            doc = json.loads(m.group(1), strict=False)
        except Exception:  # noqa: BLE001
            continue
        nodes = doc if isinstance(doc, list) else [doc]
        node = next((n for n in nodes if isinstance(n, dict) and n.get("@type") == "Event"), None)
        if not node:
            continue
        out["name"] = _clean(str(node.get("name") or ""))
        out["startDate"] = str(node.get("startDate") or "")
        out["endDate"] = str(node.get("endDate") or "")
        loc = node.get("location")
        if isinstance(loc, dict) and loc.get("name"):
            out["venue"] = _clean(str(loc["name"]))
        offers = node.get("offers")
        offers = offers if isinstance(offers, list) else ([offers] if offers else [])
        prices = []
        for o in offers:
            if not isinstance(o, dict):
                continue
            p = o.get("price")
            if isinstance(p, bool):
                continue
            try:
                prices.append(int(p))
            except Exception:  # noqa: BLE001
                pass
            if isinstance(o.get("url"), str) and o["url"].startswith("https://livepocket.jp/"):
                out.setdefault("offerUrl", o["url"])
        if prices:
            out["prices"] = sorted(set(prices))
        perf = node.get("performer")
        names = []
        for p in (perf if isinstance(perf, list) else [perf]):
            if isinstance(p, dict) and p.get("name"):
                for x in str(p["name"]).split("/"):
                    x = _clean(x)
                    if x and x not in names:
                        names.append(x)
        if names:
            out["performer"] = names[:LINEUP_MAX]
        org = node.get("organizer")
        if isinstance(org, dict):
            if org.get("name"):
                out["organizerName"] = _clean(str(org["name"]))
            u = str(org.get("url") or "").strip()
            if u.startswith("https://livepocket.jp/"):
                out["organizerUrl"] = u
        break
    t = _clean(text or "")
    sm = re.search(r"開演時間\s*(\d{1,2}[:：]\d{2})", t)
    if sm:
        out["startTime"] = _hhmm(sm.group(1))
    om = re.search(r"開場時間\s*(\d{1,2}[:：]\d{2})", t)
    if om:
        out["openTime"] = _hhmm(om.group(1))
    sales = _lp_ticket_sales(text)
    if sales:
        out["ticketSales"] = sales
    walk_texts = []
    for sec_name in ("詳細情報", "受付・チケット情報"):
        sec = _lp_marked_section(text, sec_name)
        if sec:
            walk_texts.append(_clean(sec))
    walk = walkin_from_text(*walk_texts)
    out["walkIn"], out["walkInNoteJa"], out["walkInNoteKo"] = walk
    # 🛍️ 「詳細情報」(공식 설명 본문)에 적힌 물판·체키 가격만 — 티켓 목록(受付・チケット情報)은 쓰지 않는다.
    detail_html = _lp_marked_section(text, "詳細情報")
    out["goodsPrices"] = _goods_prices.extract_goods_from_html(detail_html) if detail_html else []
    return out


def _lp_marked_section(text: str, name: str) -> str:
    m = re.search(r"<!-- ### %s start ### -->(.*?)<!-- ### %s end ### -->"
                  % (re.escape(name), re.escape(name)), text or "", re.S)
    return m.group(1) if m else ""


_LP_DT_RE = re.compile(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日[^0-9]{0,14}?(\d{1,2})[:：](\d{2})")


def _lp_iso(groups) -> str:
    return "%04d-%02d-%02dT%02d:%s+09:00" % (int(groups[0]), int(groups[1]), int(groups[2]),
                                              int(groups[3]), groups[4])


def _lp_ticket_sales(text: str) -> list:
    """LivePocket 「受付・チケット情報」 블록 → ticketSales.

    각 li.event-detail-ticket__item 안의 회차 이름·ラベル(先着/抽選)·販売受付期間을 읽는다.
    """
    sec = _lp_marked_section(text, "受付・チケット情報")
    if not sec:
        return []
    out = []
    seen = set()
    for blk in re.split(r'<li class="event-detail-ticket__item', sec)[1:]:
        tm = re.search(r'<h3 class="event-detail-ticket-head__title">(.*?)</h3>', blk, re.S)
        title_html = tm.group(1) if tm else ""
        lo_m = re.search(r'<span class="label-order">(.*?)</span>', title_html, re.S)
        lo = _clean(lo_m.group(1)) if lo_m else ""
        title = _clean(re.sub(r'<span class="label-order">.*?</span>', '', title_html, flags=re.S)) if tm else ""
        if title and (not lo or lo in title):
            label_ja = title
        else:
            label_ja = (lo + " " + title).strip()
        if not label_ja:
            continue
        pm = re.search(r'販売受付期間</dt>\s*<dd[^>]*>(.*?)</dd>', blk, re.S)
        per = _clean(pm.group(1)) if pm else ""
        matches = list(_LP_DT_RE.finditer(per))
        start = end = ""
        if len(matches) >= 2:
            start = _lp_iso(matches[0].groups())
            end = _lp_iso(matches[1].groups())
        elif len(matches) == 1:
            mm = matches[0]
            wave = per.find("〜")
            if wave >= 0 and wave < mm.start():
                end = _lp_iso(mm.groups())
            else:
                start = _lp_iso(mm.groups())
        if not start and not end:
            continue
        kind = ticket_sale_kind(label_ja + " " + lo)
        key = (label_ja, start, end)
        if key in seen:
            continue
        seen.add(key)
        out.append({"labelJa": label_ja, "labelKo": ticket_sales_label_ko(label_ja, kind),
                    "kind": kind, "start": start, "end": end, "status": ""})
    out.sort(key=lambda s: (s.get("start") or "9999", s.get("end") or ""))
    return out


def _cache_load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as fh:
            doc = json.load(fh)
        if isinstance(doc, dict) and isinstance(doc.get("entries"), dict):
            return doc["entries"]
    except Exception:  # noqa: BLE001
        pass
    return {}


def _cache_fresh(ent, now: datetime.datetime, ttl_hours: float) -> bool:
    if not isinstance(ent, dict) or not ent.get("fetchedAt"):
        return False
    try:
        at = datetime.datetime.fromisoformat(str(ent["fetchedAt"]))
        if at.tzinfo is None:
            at = at.replace(tzinfo=JST)
        return (now - at).total_seconds() < ttl_hours * 3600
    except Exception:  # noqa: BLE001
        return False


def _portal_rec_urls(rec: dict) -> list:
    """레코드의 상세·티켓 URL 후보(티켓 링크 포함) — 상세 캐시 조회용."""
    urls = []
    for l in (rec.get("ticketLinks") or []):
        if isinstance(l, dict) and l.get("url"):
            urls.append(str(l["url"]).strip().split("#")[0].split("?")[0])
    for k in ("detailUrl", "ticketUrl", "ticketURL"):
        if rec.get(k):
            urls.append(str(rec[k]).strip().split("#")[0].split("?")[0])
    out = []
    for u in urls:
        if u and u not in out:
            out.append(u)
    return out


def _cached_detail_price(entries: dict, urls: list, kind: str) -> str:
    """entries 에서 이 레코드의 TicketDive/TIGET 상세 가격(priceAware)을 찾아 돌려준다."""
    keys = []
    for u in urls:
        if kind == "ticketdive":
            m = re.search(r"https?://(?:ticketdive\.com/event/|t-dv\.com/)([A-Za-z0-9_\-]+)", u)
            if m:
                key = m.group(1)
                keys.extend([u, "https://ticketdive.com/event/%s" % key, "https://t-dv.com/%s" % key])
        else:
            m = re.search(r"https?://tiget\.net/events/(\d+)", u)
            if m:
                key = "https://tiget.net/events/%s" % m.group(1)
                keys.extend([u, key])
    seen = set()
    for k in keys:
        if k in seen:
            continue
        seen.add(k)
        ent = entries.get(k)
        if isinstance(ent, dict) and ent.get("priceAware") is True:
            price = str(ent.get("price") or "").strip()
            if price:
                return price
    return ""


def apply_cached_portal_prices(records: list) -> int:
    """상세 캐시(priceAware)에 저장된 공식 가격을 검색 레코드의 빈 price 에만 채운다.

    TicketDive 상세 보강은 포털 캐시를 만든 뒤(합성 이벤트 단계)에 돌기 때문에 그 가격이
    data/idol_portal_events.json 에는 반영되지 않는다. 검색 레코드 단계에서 캐시의 가격을
    붙여야 포털 이벤트 JSON 의 빈 price 칸이 채워진다(이미 값이 있으면 덮어쓰지 않는다).
    TicketDive·TIGET 상세 캐시 모두 이 함수를 쓴다. idolgenba 처럼 TicketDive/TIGET
    티켓 링크를 단 다른 소스 레코드도 그 링크의 캐시 가격을 쓴다.
    """
    recs = [r for r in (records or []) if isinstance(r, dict)]
    if not recs:
        return 0
    td_entries = _cache_load(os.path.join(BASE, TD_DETAIL_CACHE_REL))
    tg_entries = _cache_load(os.path.join(BASE, TIGET_CACHE_REL))
    filled = 0
    for rec in recs:
        if str(rec.get("price") or "").strip():
            continue
        urls = _portal_rec_urls(rec)
        if not urls:
            continue
        price = _cached_detail_price(td_entries, urls, "ticketdive") or _cached_detail_price(tg_entries, urls, "tiget")
        if price:
            rec["price"] = price
            filled += 1
    return filled


def _apply_livepocket_entry(rec: dict, ent: dict) -> None:
    if not isinstance(ent, dict):
        return
    if ent.get("venue"):
        rec["venue"] = ent["venue"]
    if ent.get("openTime"):
        rec["openTime"] = ent["openTime"]
    if ent.get("startTime"):
        rec["startTime"] = ent["startTime"]
    prices = [p for p in (ent.get("prices") or []) if isinstance(p, int) and not isinstance(p, bool)]
    if prices and not rec.get("price"):
        rec["price"] = "¥%s〜" % "{:,}".format(min(prices))
    perf = [str(x).strip() for x in (ent.get("performer") or []) if str(x).strip()]
    if perf and len(perf) > len(rec.get("lineup") or []):
        rec["lineup"] = perf[:LINEUP_MAX]
    if ent.get("organizerName"):
        rec["organizerName"] = ent["organizerName"]
    if ent.get("organizerUrl"):
        rec["organizerUrl"] = ent["organizerUrl"]
    if isinstance(ent.get("ticketSales"), list) and ent["ticketSales"]:
        rec["ticketSales"] = [dict(s) for s in ent["ticketSales"] if isinstance(s, dict)]
        ends = [s.get("end") for s in rec["ticketSales"] if s.get("end")]
        if ends:
            rec["saleEnd"] = max(ends)
    if ent.get("walkIn"):
        rec["walkIn"] = str(ent["walkIn"])
        if ent.get("walkInNoteJa"):
            rec["walkInNoteJa"] = ent["walkInNoteJa"]
        if ent.get("walkInNoteKo"):
            rec["walkInNoteKo"] = ent["walkInNoteKo"]


def apply_livepocket_details(records: list, cache_path: str, now: datetime.datetime,
                             budget: int = LP_DETAIL_BUDGET, ttl_hours: float = 24.0,
                             budget_tokyo: int = LP_DETAIL_BUDGET_TOKYO) -> tuple:
    """LivePocket 레코드에 상세 JSON-LD(가격·판매원·회장·개장/개연 시간)를 보강한다.

    - 모든 LivePocket 레코드에 티켓 판매 페이지(livepocket.jp/e/...) ticketLinks 를 단다.
    - 상세는 24h TTL 캐시로 재사용하고, 회당 예산까지만 새로 요청한다.
      도쿄(region=tokyo)는 budget_tokyo 로 따로 세어 오사카·고베 몫을 밀지 않는다.
    - JSON-LD 에 실제로 있는 값만 옮긴다(가격 없으면 price 비움, 매진/재고 표기도 넣지 않는다).
    """
    entries = _cache_load(cache_path)
    st = {"cached": 0, "fetched": 0, "failed": 0, "budget_left": budget,
          "fetched_tokyo": 0, "budget_tokyo_left": budget_tokyo}
    fetched_home = 0
    fetched_tokyo = 0
    todo = []
    for rec in records or []:
        if not isinstance(rec, dict) or rec.get("source") != "livepocket":
            continue
        url = str(rec.get("detailUrl") or "")
        if not url:
            continue
        rec.setdefault("ticketLinks", [{"label": "LivePocket", "url": url}])
        ent = entries.get(url)
        is_tokyo = str(rec.get("region") or "") == "tokyo"
        if _cache_fresh(ent, now, ttl_hours):
            st["cached"] += 1
        elif (fetched_tokyo < budget_tokyo) if is_tokyo else (fetched_home < budget):
            if is_tokyo:
                fetched_tokyo += 1
                st["fetched_tokyo"] += 1
            else:
                fetched_home += 1
            st["fetched"] += 1
            todo.append((rec, url, is_tokyo))
        if isinstance(ent, dict) and _cache_fresh(ent, now, ttl_hours):
            _apply_livepocket_entry(rec, ent)

    # 예산 안에서 새로 받을 상세를 병렬 요청(ThreadPool 6 · 호스트당 3 · 스레드 슬립 0.35s).
    def _fetch(item):
        rec, url, _is_tokyo = item
        try:
            txt = http_get_limited(url, timeout=20)
            time.sleep(0.35)
            ent = parse_livepocket_detail(txt)
            ent["fetchedAt"] = now.isoformat(timespec="seconds")
            return rec, url, ent, None
        except Exception as exc:  # noqa: BLE001
            return rec, url, None, type(exc).__name__

    for rec, url, ent, err in map_parallel(_fetch, todo, workers=FETCH_WORKERS):
        if err is not None or not isinstance(ent, dict):
            st["failed"] += 1
            continue
        entries[url] = ent
        _apply_livepocket_entry(rec, ent)
    st["budget_left"] = max(0, budget - fetched_home)
    st["budget_tokyo_left"] = max(0, budget_tokyo - fetched_tokyo)
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    return st, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def _livepocket_url(ev: dict) -> str:
    urls = []
    for l in (ev.get("ticketLinks") or []):
        if isinstance(l, dict) and l.get("url"):
            urls.append(str(l["url"]))
    for k in ("ticketUrl", "ticketURL", "detailUrl"):
        if ev.get(k):
            urls.append(str(ev[k]))
    for u in urls:
        m = re.search(r"https?://livepocket\.jp/e/[A-Za-z0-9_\-]+", u)
        if m:
            return m.group(0)
    return ""


def apply_livepocket_enrichment(events: list, today: datetime.date, now: datetime.datetime,
                                cache_path: str, budget: int = 20, ttl_hours: float = 24.0,
                                days: int = 120) -> tuple:
    """LivePocket 링크가 있는 이벤트에 판매 일정(ticketSales)·당일권 근거를 보강한다.

    - 포털 수집 때 쓰는 것과 같은 캐시(data/idol_livepocket_cache.json)를 공유한다.
    - 상세를 새로 읽은 경우에만 ticketSales·walkIn 을 캐시에 채운다(24시간 TTL·회당 budget).
    - ticketSales 키가 없는 옛 캐시 항목은 신선해도 한 번 보강한다.
    """
    entries = _cache_load(cache_path)
    out = {"enriched": 0, "fetched": 0, "failed": 0, "cached": 0, "budget_left": budget,
           "sales": 0, "walkin_ok": 0, "walkin_ng": 0, "walkin_unknown": 0}
    last = today + datetime.timedelta(days=days)
    candidates = []
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "")
        if not start or start < today.isoformat() or start > last.isoformat():
            continue
        url = _livepocket_url(ev)
        if not url:
            continue
        candidates.append((ev, url))
    todo = []
    todo_urls = set()
    for ev, url in candidates:
        ent = entries.get(url)
        fresh = (_cache_entry_fresh(ent, now, ttl_hours) and isinstance(ent, dict)
                 and "ticketSales" in ent and "goodsPrices" in ent)
        if not fresh and url not in todo_urls and len(todo) < budget:
            todo_urls.add(url)
            todo.append((ev, url))
        elif fresh or url in todo_urls:
            out["cached"] += 1      # 같은 상세 URL 을 쓰는 이벤트 — 한 번만 받는다
    out["fetched"] = len(todo)

    def _fetch_lp(item):
        ev, url = item
        try:
            txt = http_get_limited(url, timeout=20)
            ent = parse_livepocket_detail(txt)
            ent["fetchedAt"] = now.isoformat(timespec="seconds")
            time.sleep(0.4)
            return url, ent, None
        except Exception as exc:  # noqa: BLE001
            return url, None, type(exc).__name__

    for url, ent, err in map_parallel(_fetch_lp, todo, workers=FETCH_WORKERS):
        if err is not None:
            out["failed"] += 1
            continue
        entries[url] = ent

    for ev, url in candidates:
        ent = entries.get(url)
        if not isinstance(ent, dict):
            continue
        applied = False
        if isinstance(ent.get("ticketSales"), list) and ent["ticketSales"]:
            ev["ticketSales"] = [dict(s) for s in ent["ticketSales"] if isinstance(s, dict)]
            ends = [s.get("end") for s in ev["ticketSales"] if s.get("end")]
            if ends:
                ev["saleEnd"] = max(ends)
            applied = True
        if ent.get("walkIn"):
            ev["walkIn"] = str(ent["walkIn"])
            if ent.get("walkInNoteJa"):
                ev["walkInNoteJa"] = ent["walkInNoteJa"]
            if ent.get("walkInNoteKo"):
                ev["walkInNoteKo"] = ent["walkInNoteKo"]
            applied = True
        gp = ent.get("goodsPrices")
        if isinstance(gp, list) and gp and _goods_prices.attach_goods(ev, gp, source_url=url):
            applied = True
        if applied:
            out["enriched"] += 1
    out["budget_left"] = max(0, budget - out["fetched"])
    for ev, _ in candidates:
        if ev.get("ticketSales"):
            out["sales"] += 1
        w = str(ev.get("walkIn") or "unknown")
        if w == "ok":
            out["walkin_ok"] += 1
        elif w == "ng":
            out["walkin_ng"] += 1
        else:
            out["walkin_unknown"] += 1
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    return out, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


# --------------------------------------------------------------------------- Eventernote (eventernote.com)
_EN_NOISE = re.compile(
    r"お笑い|演劇|ミュージカル|落語|コメディ|芝居|セミナー|展示会|スポーツ|プロレス|格闘技|花火|"
    r"トークショー|トークイベント|トークライブ|撮影会|チェキ会|お渡し会|サイン会|上映会|視聴会|"
    r"試写会|オンライン|配信|オフ会|ファンミ|バースデーイベント|誕生日イベント|リーディングドラマ|朗読|"
    r"ROCK\s*BAR|ROCK\s*FESTIVAL|ロックバー|ロックフェス|ヴィジュアル系|V系|ハードロック|ヘヴィメタル|メタル")
_EN_IDOL_KW = re.compile(
    r"アイドル|対バン|定期公演|生誕祭|生誕ライブ|生誕公演|ワンマンライブ|ワンマン公演|フェス|TIF|"
    r"推し活|卒業ライブ|卒業公演|お披露目|リリースイベント|ミニライブ|デビューライブ|デビュー公演|デビューLIVE")

EVENTENTERNOTE_PLACES = (
    (515, "梅田バナナホール(BananaHall)", "osaka"),
    (821, "梅田amHALL(アムホール)", "osaka"),
    (474, "大阪城音楽堂", "osaka"),
    (59, "京都KBSホール", "other"),
    (19195, "GLION ARENA KOBE(ジーライオンアリーナ神戸)", "kobe"),
    # --- 도쿄 확장 (2026-12-27) — eventernote.com/places/{id} 확정 3곳 ---
    (884, "秋葉原P.A.R.M.S", "tokyo"),
    (7880, "白金高輪SELENE b2", "tokyo"),
    (200, "HOLIDAY SHINJUKU", "tokyo"),
    # --- 무료 야외·인스토어 확장 (2026-12-27) ---
    # 430 池袋サンシャインシティ アルパB1F 噴水広場 — 도쿄 이케부쿠로, 상업시설 무료 공개 라이브(성우·아이돌 리리이벤트).
    (430, "池袋サンシャインシティ アルパB1F 噴水広場", "tokyo"),
    # 704 タワーレコード梅田NU茶屋町店 — 오사카 우메다 인스토어. tower.jp 는 503(장애)이라 Eventernote 로 받는다.
    (704, "タワーレコード梅田NU茶屋町店", "osaka"),
)
EVENTENTERNOTE_OSAKA_PREF = 27
EVENTENTERNOTE_HYOGO_PREF = 28
EVENTENTERNOTE_TOKYO_PREF = 13
EN_PAGE_SIZE = 30
EN_PLACE_MAX_PAGES = 4
EN_MONTH_MAX_PAGES = 8
# 도쿄 월 검색은 페이지가 많다(30행 × 30~60페이지) — 15분 예산 안에서 3페이지씩만 읽는다.
# (2026-12-27 2차 대확장부터 도쿄는 아래 day+limit=100 일별 검색으로 바뀌어 옛 값은 대원 호환용으로만 남긴다.)
EN_MONTH_MAX_PAGES_TOKYO = 3
# 도쿄 팬접촉 키워드 검색은 키워드당 1페이지(11키워드 × 4페이지=44요청 방지).
EN_WORD_MAX_PAGES_TOKYO = 1
EN_WORD_MAX_PAGES = 4
# 2026-12-27 도쿄 2차 대확장 — Eventernote 도쿄는 `year&month&day&prefecture_id=13&limit=100` 일별 검색.
# 1요청/일로 그날 도쿄 전체(46~96행)를 받는다(월 페이지 30행×30~60p 를 3p 만 읽던 것보다 촘촘하고 적다).
EN_DAY_LIMIT = 100
EN_DAY_TOKYO_MAX_PAGES = 2      # 하루 100행이 꽉 찬 날만 2페이지



def _eventernote_rows(text: str, venue_fallback: str = "") -> list:
    """Eventernote 목록(gb_event_list) HTML → 원시 행 목록.

    한 행: 2027-01-31(日) / <h4><a href=/events/497151>제목</a></h4> /
   会場: <a href=/places/..>회장</a> / '開場 14:30 開演 16:00 終演 19:00' / 출연자 링크 목록.
    """
    src = text or ""
    i = src.find('gb_event_list')
    if i >= 0:
        src = src[i:]
    out = []
    for blk in re.split(r'(?=<li class="clearfix)', src)[1:]:
        try:
            dm = re.search(r'class="day\d">\s*(\d{4}-\d{2}-\d{2})', blk)
            tm = re.search(r'<h4><a href="/events/(\d+)">(.*?)</a></h4>', blk, re.S)
            if not dm or not tm:
                continue
            vm = re.search(r'会場:\s*<a href="/places/\d+">(.*?)</a>', blk, re.S)
            venue = _clean(vm.group(1)) if vm else venue_fallback
            am = re.search(r'<div class="actor">(.*?)</div>', blk, re.S)
            actors = []
            if am:
                for x in re.findall(r'<a href="/actors/[^"]*">(.*?)</a>', am.group(1), re.S):
                    nm = _clean(x)
                    if nm and nm not in ("出演者:", "出演者") and nm not in actors:
                        actors.append(nm)
            t = _clean(blk)
            om = re.search(r"開場\s*(\d{1,2}[:：]\d{2})", t)
            sm = re.search(r"開演\s*(\d{1,2}[:：]\d{2})", t)
            out.append({"enId": tm.group(1), "date": dm.group(1), "title": _clean(tm.group(2)),
                        "venue": venue, "openTime": _hhmm(om.group(1)) if om else "",
                        "startTime": _hhmm(sm.group(1)) if sm else "", "lineup": actors[:LINEUP_MAX]})
        except Exception:  # noqa: BLE001
            continue
    return out


def is_eventernote_idol(rec: dict, matcher: dict) -> bool:
    """Eventernote 행이 아이돌 공연인지 — strict.

    출연진 이름(정규화 정확 일치)이 target_type=idol 팀 DB 와 같거나,
    아이돌 강한 키워드가 제목에 있을 때만. 밴드/메탈/토크/撮影会 등은 먼저 뺀다.
    """
    text = str(rec.get("title") or "") + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
    if _EN_NOISE.search(text) or is_non_idol_band_text(text):
        return False
    if _team_norm_hit(rec.get("lineup") or [], matcher, trusted_only=True):
        return True
    return bool(_EN_IDOL_KW.search(text))


def is_eventernote_fanmeet_idol(rec: dict, matcher: dict) -> bool:
    """Eventernote 팬 접촉형 키워드 검색 행이 아이돌 관련인지 — 팀(trusted) 일치 또는 강한 아이돌 키워드."""
    title = str(rec.get("title") or "")
    if not _FANMEET_RE.search(title):
        return False
    if _FANMEET_NOISE.search(title) or _NOT_IDOL.search(title):
        return False
    text = title + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
    if is_non_idol_band_text(text):
        return False
    if _team_norm_hit(rec.get("lineup") or [], matcher, trusted_only=True):
        return True
    return bool(_IDOL_STRONG_KW.search(text))


def parse_eventernote_events(text: str, today: datetime.date, horizon: int,
                             region: str = "osaka", venue_fallback: str = "") -> list:
    """Eventernote 목록 HTML → 오늘~horizon 일 rec 목록."""
    last = (today + datetime.timedelta(days=horizon)).isoformat()
    out = []
    for r in _eventernote_rows(text, venue_fallback):
        if r["date"] < today.isoformat() or r["date"] > last:
            continue
        out.append({
            "source": "eventernote",
            "date": r["date"],
            "detailUrl": "https://www.eventernote.com/events/%s" % r["enId"],
            "title": r["title"],
            "venue": r["venue"],
            "openTime": r["openTime"],
            "startTime": r["startTime"],
            "lineup": r["lineup"],
            "region": region,
            "long": True,
            "enId": r["enId"],
        })
    return out


# --------------------------------------------------------------------------- LiveFans (livefans.jp)
# 보조 소스 — robots.txt 가 403(판정 불가)이라 하루 1회(24h TTL 캐시)·단일 스레드·
# 요청 사이 지연으로만 읽고, target_type=idol 팀(또는 장르 'アイドル')만 남긴다.
LIVEFANS_VENUES = (
    (6796, "amHALL", "osaka"),
    (1337, "BananaHall", "osaka"),
    (4381, "大阪城音楽堂", "osaka"),
    (10832, "GLION ARENA KOBE", "kobe"),
    (2671, "KBSホール", "other"),
    (1349, "なんばHatch", "osaka"),
)
LF_PAGE_SIZE = 20
LF_MAX_PAGES = 4
LF_CACHE_REL = os.path.join("data", "idol_livefans_cache.json")


def _livefans_blocks(text: str) -> list:
    parts = re.split(r'(?=<div class="(?:whiteBack )?midBox)', text or "")
    return [p for p in parts if p.startswith('<div class="whiteBack midBox') or p.startswith('<div class="midBox')]


def parse_livefans_venue_page(text: str, venue: str = "", region: str = "osaka") -> list:
    """LiveFans 회장 '開催予定' 목록 → rec 목록 (상세 페이지는 요청하지 않는다).

    전체 페이지 형식(div.whiteBack.midBox, div.genres 포함)과 경량 형식(div.midBox.liveBox) 모두 읽는다.
    """
    out = []
    for blk in _livefans_blocks(text):
        try:
            eid = re.search(r'href="/events/(\d+)"', blk)
            tm = (re.search(r'<h3 class="artistName"><a href="/events/\d+"[^>]*>(.*?)</a></h3>', blk, re.S)
                  or re.search(r'<p class="title"><a href="/events/\d+"[^>]*>(.*?)</a></p>', blk, re.S))
            if not eid or not tm:
                continue
            title = _clean(tm.group(1))
            dtm = re.search(r'<time datetime="([\d\-]+)T(\d{2}:\d{2})?', blk)
            if not dtm:
                dm = re.search(r'(\d{4})/(\d{1,2})/(\d{1,2})', blk)
                if not dm:
                    continue
                day = "%04d-%02d-%02d" % (int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
                tm2 = re.search(r'\d{4}/\d{1,2}/\d{1,2}[^<\n]*?(\d{1,2}:\d{2})', blk)
                start_t = tm2.group(1) if tm2 else ""
            else:
                day = dtm.group(1)
                start_t = dtm.group(2) or ""
            vm = re.search(r'[＠@]\s*([^<()（）]+?)\s*[（(]([^）)]+)[）)]', blk)
            vname = _clean(vm.group(1)) if vm else venue
            gm = (re.search(r'<p class="guestArtist">(.*?)</p>', blk, re.S)
                  or re.search(r'<p class="artist">(.*?)</p>', blk, re.S))
            guests = ""
            if gm:
                guests = _clean(re.sub(r"^\s*\[出演\]\s*", "", _clean(gm.group(1))))
            lineup = [x.strip() for x in re.split(r"[,，、]", guests) if x.strip() and x.strip() != "未定"]
            gmatch = re.search(r'<div class="genres"[^>]*>(.*?)</div>', blk, re.S)
            genres = _clean(gmatch.group(1)) if gmatch else ""
            out.append({"source": "livefans", "date": day,
                        "detailUrl": "https://www.livefans.jp/events/%s" % eid.group(1),
                        "title": title, "venue": vname, "startTime": start_t,
                        "lineup": lineup[:LINEUP_MAX], "region": region, "long": True,
                        "lfId": eid.group(1), "lfGenres": genres})
        except Exception:  # noqa: BLE001
            continue
    return out


def is_livefans_idol(rec: dict, matcher: dict) -> bool:
    """LiveFans 행을 target_type=idol 만 남긴다(록·비주얼계·뮤지컬·조니스 계열 장르 오탐 방지).

    - 장르에 'アイドル' 이 있으면(ロックアイドル 포함) 채택.
    - 없으면 출연진 이름이 target_type=idol 팀 DB 와 정규화 정확 일치할 때만.
    - ROCK BAR·메탈·토크 등 노이즈는 먼저 뺀다.
    """
    text = str(rec.get("title") or "") + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
    if _EN_NOISE.search(text) or is_non_idol_band_text(text):
        return False
    if "アイドル" in str(rec.get("lfGenres") or ""):
        return True
    return _team_norm_hit(rec.get("lineup") or [], matcher, trusted_only=True)


def collect_livefans(today: datetime.date, horizon: int, cache_path: str,
                     now: datetime.datetime, matcher: dict, ttl_hours: float = 24.0) -> tuple:
    """LiveFans 회장 6곳 '開催予定' 페이지 → (recs, stats, cache_text).

    - 회장별 24h TTL 캐시: 신선하면 요청 없이 재사용(5분 cron 마다 긁지 않는다).
    - 신선하지 않으면 회장 페이지를 1페이지부터 순서대로(지연 1.0s) 읽고, 20건 미만이면 끝.
    - 실패하면 직전 캐시가 있으면 그대로 쓰고, 없으면 건너뛴다.
    """
    entries = _cache_load(cache_path)
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "cached_venues": 0, "fetched_venues": 0}
    last = (today + datetime.timedelta(days=horizon)).isoformat()
    out = []
    for vid, venue, region in LIVEFANS_VENUES:
        key = str(vid)
        ent = entries.get(key)
        if _cache_fresh(ent, now, ttl_hours):
            st["cached_venues"] += 1
        else:
            recs = []
            ok = True
            for page in range(1, LF_MAX_PAGES + 1):
                if page == 1:
                    url = "https://www.livefans.jp/search/venue/%d?year=after&sort=1" % vid
                else:
                    url = "https://www.livefans.jp/search/venue/%d/page:%d?&year=after&sort=1" % (vid, page)
                try:
                    txt = http_get(url, timeout=20)
                    st["pages_ok"] += 1
                except Exception:  # noqa: BLE001
                    st["pages_failed"] += 1
                    ok = False
                    break
                got = parse_livefans_venue_page(txt, venue=venue, region=region)
                for r in got:
                    if r["date"] >= today.isoformat() and is_livefans_idol(r, matcher):
                        recs.append(r)
                time.sleep(1.0)
                if len(_livefans_blocks(txt)) < LF_PAGE_SIZE:
                    break
            if ok:
                st["fetched_venues"] += 1
                ent = {"fetchedAt": now.isoformat(timespec="seconds"), "venue": venue, "records": recs}
                entries[key] = ent
        for r in (ent or {}).get("records") or []:
            if not isinstance(r, dict):
                continue
            if r.get("date", "") < today.isoformat() or r.get("date", "") > last:
                continue
            out.append(r)
            st["records"] += 1
    st["kept"] = len(out)
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    return out, st, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


# --------------------------------------------------------------------------- タワーレコード渋谷店 (S3 JSON)
# 2026-12-27 확장 (무료 야외·인스토어 1순위). 공식 사이트(https://www.towershibuya.jp/history/events)는 SPA 라서
# 화면이 읽는 공개 S3 JSON 을 그대로 읽는다:
#   https://tshibuya-calendar-json-bucket.s3.ap-northeast-1.amazonaws.com/events_YYYY-MM_.json
# 이번 달·다음 달 2개 파일만 GET(각 20~130KB, 생일 없는 달은 404 → 건너뜀). data.posts.nodes[] 에 제목·날짜·
# 시각(eventTime/eventTimeDetail)·태그(아티스트)·층 카테고리가 있다.
# - 5F·屋上·B1F CUTUP STUDIO·7F 는 아이돌 인스토어(미니라이브·特典会·フリーライブ)가 대부분이지만
#   6F TOWER VINYL(DJ·레코드 행사)·8F TOWER CLASSICAL·토크/사진집 행사·비아이돌 밴드도 섞여 있다.
#   → 층 카테고리(VINYL·CLASSICAL)를 먼저 빼고, 잡음(토크·DJ·전시·사진집 …)과 비아이돌 밴드 이름을 뺀 뒤
#     아이돌·인스토어·프리라이브 표기가 있는 행사만 남긴다.
TW_S3_URL = "https://tshibuya-calendar-json-bucket.s3.ap-northeast-1.amazonaws.com/events_%04d-%02d_.json"
TW_VENUE_JA = "タワーレコード渋谷店"
TW_EVENT_PAGE = "https://www.towershibuya.jp/history/events"
TW_EVENT_BASE = "https://www.towershibuya.jp/history"
_TW_NOISE_CAT = re.compile(r"TOWER VINYL|TOWER CLASSICAL|タワーレコード渋谷店6F")
_TW_NOISE_HARD = re.compile(
    r"お笑い|落語|写真集|サイン本|上映|試写|配信|オンライン|セミナー|展示|POP[\s・\-]?UP|ポップアップ|"
    r"コメディ|朗読|クラシック|オーケストラ|\bDJ\b|DJイベント|DJ\s*PARTY|\bDVD\b|Blu-?ray|延期|中止", re.I)
# 토크 행사는 원칙적으로 빼되, 'ミニライブ＆トークショー' 처럼 라이브가 함께 있는 아이돌 행사는 살린다.
_TW_NOISE_TALK = re.compile(r"トークショー|トークイベント|トークライブ|トーク＆|トーク&|語る")
_TW_LIVE = re.compile(r"ミニライブ|フリーライブ|無料(?:ミニ)?ライブ|release\s*live|Free\s*Live", re.I)
_TW_IDOL = re.compile(
    r"ミニライブ|フリーライブ|無料(?:ミニ)?ライブ|release\s*live|特典会|インストア|リリースイベント|"
    r"RELEASE\s*EVENT|リリース記念|発売記念|合同イベント|合同フリーライブ|フリーイベント|Free\s*Live|"
    r"お渡し会|チェキ|サイン会|アイドル|生誕|定期公演|ワンマン|デビュー|お披露目|FCイベント|"
    r"ファンミ|撮影会|感謝祭|プレデビュー|pre-?debut|イベント開催が決定|JACK\s+in|Free\s+Found", re.I)
# 무료 표기(제목) — 무료로 관람할 수 있는 라이브. priceJpy 0 근거는 price="観覧無料" 에서 나온다.
_TW_FREE = re.compile(
    r"フリーライブ|無料(?:ミニ)?ライブ|入場無料|観覧無料|Free\s+(?:Live|Found)|フリーイベント|FREE\s*インストア", re.I)


def is_tower_shibuya_idol(rec: dict, matcher: dict = None) -> bool:
    """タワーレコード渋谷店 S3 행사 1건이 아이돌·프리라이브인지 판정."""
    cats = rec.get("cats") or []
    text = str(rec.get("title") or "") + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
    if any(_TW_NOISE_CAT.search(c) for c in cats):
        return False
    if _NOT_IDOL.search(text) or _GOODS_ONLY.search(text) or is_non_idol_band_text(text):
        return False
    if _TW_NOISE_HARD.search(text):
        return False
    if _TW_NOISE_TALK.search(text) and not _TW_LIVE.search(text):
        return False
    if matcher:
        if _team_norm_hit(rec.get("lineup") or [], matcher):
            return True
        for nm in matcher.get("ja") or []:
            if nm and nm in text:
                return True
    return bool(_TW_IDOL.search(text))


def parse_tower_shibuya_posts(doc, today: datetime.date, horizon: int) -> list:
    """S3 JSON(events_YYYY-MM_.json) → 오늘~horizon 행사 rec 목록(아이돌 판정 전)."""
    out = []
    nodes = (((doc or {}).get("data") or {}).get("posts") or {}).get("nodes") or []
    last = (today + datetime.timedelta(days=horizon)).isoformat()
    for p in nodes:
        try:
            if not isinstance(p, dict):
                continue
            acf = p.get("eventACF") or {}
            d = str(acf.get("eventDate") or "").strip()[:10]
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", d) or d < today.isoformat() or d > last:
                continue
            title = _clean(str(p.get("title") or ""))
            if not title:
                continue
            day = datetime.date.fromisoformat(d)
            tags = [str(t.get("name") or "").strip() for t in ((p.get("tags") or {}).get("nodes") or [])
                    if isinstance(t, dict) and str(t.get("name") or "").strip()]
            cats = [str(c.get("name") or "").strip() for c in ((p.get("categories") or {}).get("nodes") or [])
                    if isinstance(c, dict) and str(c.get("name") or "").strip()]
            start_t = _hhmm(str(acf.get("eventTime") or ""))
            if not start_t:
                m = re.search(r"(\d{1,2})[:：](\d{2})", str(acf.get("eventTimeDetail") or ""))
                if m:
                    start_t = _hhmm(m.group(0))
            bid = p.get("databaseId")
            # 공식 SPA 의 상세 라우트 /history/{YYYY}/{M}/{D}/{databaseId} (basename=/history, 0 패딩 없음)
            detail_url = ("%s/%d/%d/%d/%s" % (TW_EVENT_BASE, day.year, day.month, day.day, bid)) if bid else ""
            rec = {"source": "tower_shibuya", "date": d, "title": title, "venue": TW_VENUE_JA,
                   "lineup": tags[:LINEUP_MAX], "startTime": start_t, "region": "tokyo", "long": True,
                   "detailUrl": detail_url, "cats": cats}
            if _TW_FREE.search(title + " " + " ".join(tags)):
                rec["price"] = "観覧無料"
                rec["walkIn"] = "ok"
                rec["walkInNoteJa"] = "観覧無料"
                rec["walkInNoteKo"] = "관람 무료"
            out.append(rec)
        except Exception:  # noqa: BLE001
            continue
    return out


# --------------------------------------------------------------------------- 湊町リバープレイス (プラザ1/3)
# 오사카 난바 湊町リバープレイス 야외 광장(プラザ1·プラザ3) 공식 이벤트 공지. 서버렌더 HTML 25KB, 목록 1장당 2 GET.
#   <li><time>2026年12月27日</time><div class="ctg_info-plaza1">プラザ１</div><p class="subpage_txt">押忍フェス</p>
# 시각·출연진은 없고 제목·날짜·플라자뿐. 아이돌·음악 페스와 프리라이브만 남기고 프리마켓·고스펠·마라톤 등은 뺀다.
# 주의: 목록에 '2027年12月11日 イサミッチフェス'(실제 2026-12-11, 링크 URL 이 /2026-12-11/)처럼
# 연도가 잘못 적힌 행이 있어 날짜가 오늘보다 1년 넘게 먼 행은 받지 않는다.
RV_PLAZAS = (
    ("info-plaza1", "湊町リバープレイス プラザ1",
     "https://www.oud.co.jp/riverplace/info/info-plaza/info-plaza1/"),
    ("info-plaza3", "湊町リバープレイス プラザ3",
     "https://www.oud.co.jp/riverplace/info/info-plaza/info-plaza3/"),
)
_RV_NOISE = re.compile(
    r"フリーマーケット|マーケット|ゴスペル|マラソン|日本酒|ハワイ|Hawaii|太鼓|吹奏楽|よさこい|ダンス|健康|"
    r"マルシェ|物産|スポーツ|バスケ|HOOP|ヨガ|体操|講座|セミナー|展示|フェア|ランニング|ウォーク|清掃|献血|"
    r"チャリティ|クリスマス", re.I)
_RV_LIVE = re.compile(
    r"フェス|Fes|FES|CIRCUIT|サーキット|ライブ|LIVE|リリース|アイドル|生誕|定期公演|ワンマン|対バン|"
    r"ガールズ|少女|♡|推し|デビュー|お披露目|パフォーマンス|Lumi7|Aster")
# x.com·instagram 등 SNS 프로필·게시물 링크는 행사별 고유 페이지가 아니어서(같은 계정 링크가 여러 행사에 반복)
# detailUrl 로 쓰면 id 해시가 겹친다 → 대신 고유한 공식 페이지 링크만 쓴다.
_RV_SOCIAL = re.compile(r"^https?://(?:www\.)?(?:x\.com|twitter\.com|instagram\.com|facebook\.com)/", re.I)


def is_riverplace_idol(title: str) -> bool:
    t = title or ""
    if not t or _RV_NOISE.search(t) or _NOT_IDOL.search(t) or _GOODS_ONLY.search(t) or is_non_idol_band_text(t):
        return False
    return bool(_RV_LIVE.search(t))


def parse_riverplace_list(text: str, venue: str, today: datetime.date, horizon: int) -> list:
    """湊町リバープレイス 플라자1/3 목록 HTML → 오늘~horizon 아이돌·음악 페스 rec 목록.

    목록에는 무료·시각 표기가 없다 — 가격·워크인은 추정하지 않고 비워 둔다(unknown).
    """
    out = []
    last = (today + datetime.timedelta(days=horizon)).isoformat()
    hard_last = (today + datetime.timedelta(days=180)).isoformat()  # 2027年12月11日 같은 연도 오타 가드
    used_urls = set()
    for blk in re.findall(r'<li class="font_mplusone">(.*?)</li>', text or "", re.S):
        try:
            tm = re.search(r"<time>(.*?)</time>", blk, re.S)
            pm = re.search(r'<p class="subpage_txt">(.*?)</p>', blk, re.S)
            if not tm or not pm:
                continue
            title = _clean(pm.group(1))
            dtext = _clean(tm.group(1))
            # '2026年11月21日～22日' 는 시작일만, '11月8日' 처럼 연도 없는 행은 연도를 알 수 없어 건너뛴다.
            dm = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", dtext)
            if not dm:
                continue
            try:
                day = datetime.date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            except ValueError:
                continue
            hm = re.search(r'href="([^"]+)"', blk)
            href = html.unescape(hm.group(1)).strip() if hm else ""
            # 연도 오타 보정: 링크 URL 에 같은 월·일의 연도가 적혀 있고 그 해만 다르면 링크의 해를 따른다
            # (例: 2027年12月11日 イサミッチフェス ↔ https://suzukitaro133ent.jp/2026-12-11/).
            um = re.search(r"/(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})", href)
            if um and int(um.group(2)) == day.month and int(um.group(3)) == day.day and int(um.group(1)) != day.year:
                try:
                    day = datetime.date(int(um.group(1)), day.month, day.day)
                except ValueError:
                    pass
            d = day.isoformat()
            if d < today.isoformat() or d > last or d > hard_last:
                continue
            if not is_riverplace_idol(title):
                continue
            detail_url = ""
            if href.startswith("http") and not _RV_SOCIAL.match(href) and href not in used_urls:
                detail_url = href
                used_urls.add(href)
            out.append({"source": "riverplace", "date": d, "title": title, "venue": venue,
                        "lineup": [], "region": "osaka", "long": True, "detailUrl": detail_url})
        except Exception:  # noqa: BLE001
            continue
    return out


# --------------------------------------------------------------------------- あべの/もりのみや キューズモール
# 두 몰이 같은 템플릿(qs-mall.jp/{abeno,morinomiya}/event/)이다. 목록에서 카테고리 '芸能'만 골라
# 상세 1회씩 GET → 시각·층(会場)·관람 무료를 확인한다. 2026-12-27 현재 芸能 은 あべの 5건(그중 전시 2)·
# もりのみや 1건이고, 전시(ポスター·パネル展示)는 라이브가 아니므로 제목 단계에서 뺀다.
QS_MALLS = (
    ("abeno", "あべのキューズモール", "https://qs-mall.jp/abeno/event/", "qs_abeno"),
    ("morinomiya", "もりのみやキューズモールBASE", "https://qs-mall.jp/morinomiya/event/", "qs_morinomiya"),
)
_QS_NOISE_TITLE = re.compile(
    r"展示|パネル|ポスター|POP[\s・\-]?UP|ポップアップ|フォトスポット|スタンプラリー|キャンぺ?ーン|抽選会|フェア|特集|プレゼント")
_QS_LIVE = re.compile(
    r"ミニライブ|ライブ|特典会|撮影会|お渡し会|サイン会|握手会|チェキ会|お見送り会|ハイタッチ|リリースイベント|"
    r"トークショー|パフォーマンス|ステージ")
_QS_FREE = re.compile(
    r"観覧無料|入場無料|観覧フリー|フリー観覧|観覧はフリー|無料でご観覧|どなたでも無料|フリー入場|無料観覧")


def parse_qs_event_list(text: str) -> list:
    """qs-mall.jp/{abeno,morinomiya}/event/ 목록 HTML → 카드 목록(category·title·href·dateText)."""
    out = []
    for blk in re.split(r'<div class="l-content-item[^"]*">', text or "")[1:]:
        hm = re.search(r'href="([^"]+)"', blk)
        cm = re.search(r'class="event_cat[^"]*">(.*?)</p>', blk, re.S)
        tm = re.search(r'class="title[^"]*">(.*?)</p>', blk, re.S)
        if not hm or not tm:
            continue
        href = html.unescape(hm.group(1)).split("?")[0]
        out.append({"href": href, "category": _clean(cm.group(1)) if cm else "",
                    "title": _clean(tm.group(1))})
    return out


def _qs_body_text(art: str) -> str:
    """상세 HTML 의 event-detail 본문(관련 키워드 앞까지)을 줄바꿈 있는 텍스트로."""
    di = art.find('<div class="event-detail">')
    body = art[di:] if di >= 0 else art
    body = body.split('class="related-keywords"')[0]
    body = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
    body = html.unescape(re.sub(r"<[^>]+>", " ", body))
    lines = [re.sub(r"\s+", " ", x).strip() for x in body.split("\n")]
    return "\n".join(x for x in lines if x)


def _qs_extract_venue(body_text: str) -> str:
    text = body_text or ""
    for m in re.finditer(r"(?:【会場】|■\s*会場\s*[:：]?|会場\s*[:：])\s*([^\n]{2,60})", text):
        cand = re.sub(r"\s+", " ", m.group(1)).strip(" /・")
        if not cand or re.search(r"への|のお問|まで|では|のご案内", cand):
            continue
        return cand[:60]
    m = re.search(r"((?:あべの|もりのみや)[^\n]{0,16}?キューズモール(?:BASE)?(?:\s*[0-9０-９]+F[^\n/【（(]{0,20})?)", text)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip()
    return ""


def parse_qs_event_detail(text: str) -> dict:
    """qs-mall.jp/{mall}/event/detail/{id} → 카테고리·제목·날짜·시각·회장·관람무료·라이브 여부."""
    src = text or ""
    out = {"category": "", "title": "", "date": "", "endDate": "", "startTime": "",
           "venue": "", "free": False, "live": False}
    a = src.find('<article class="article">')
    art = src[a:] if a >= 0 else src
    cm = re.search(r'class="event-category[^"]*">(.*?)</p>', art, re.S)
    out["category"] = _clean(cm.group(1)) if cm else ""
    hm = re.search(r'<h1[^>]*class="[^"]*l-title-line[^"]*"[^>]*>(.*?)</h1>', art, re.S)
    if not hm:
        hm = re.search(r"<h1[^>]*>(.*?)</h1>", art, re.S)
    out["title"] = _clean(hm.group(1)) if hm else ""
    dm = re.search(r"<dt>\s*日程\s*</dt>\s*<dd>(.*?)</dd>", art, re.S)
    date_html = dm.group(1) if dm else ""
    dates = re.findall(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", date_html)
    if dates:
        out["date"] = "%04d-%02d-%02d" % tuple(int(x) for x in dates[0])
        if len(dates) > 1:
            out["endDate"] = "%04d-%02d-%02d" % tuple(int(x) for x in dates[-1])
    rest = _clean(re.sub(r"<span>.*?</span>", " ", date_html, count=1, flags=re.S))
    if rest:
        out["startTime"] = _hhmm(rest)  # '[1部]13:00～、[2部]15:30～' → 첫 시각
    body = _qs_body_text(art)
    out["free"] = bool(_QS_FREE.search(out["title"] + "\n" + body))
    out["live"] = bool(_QS_LIVE.search(out["title"]) or _QS_LIVE.search(body))
    out["venue"] = _qs_extract_venue(body)
    if not out["startTime"]:
        m = re.search(r"(?:ライブ開演|開演|START|スタート)\s*[:：]?\s*(\d{1,2}[:：]\d{2})", body)
        if m:
            out["startTime"] = _hhmm(m.group(1))
    return out


# --------------------------------------------------------------------------- 수집 오케스트레이션
# TicketDive 검색은 q 하나에 공연 20건(날짜순)까지만 돌려준다. 지역 키워드만 쓰면 회장에 공연이 몰린
# 기간에는 먼 날짜 공연이 20건 밖으로 밀려 빠진다 — 2027-01-31 HABATAKE! IDOL!! Vol.32 @ BananaHall
# (梅田 검색 20건이 2027-01-08 에서 끝났다)이 그 예. 회장명으로 따로 물으면 그 회장 공연만 돌아와
# (대개 20건 미만) 창 끝까지 들어온다. 2026-12-26 실측으로 지역어 13개 검색 70건 →
# 회장명 포함 136건(오사카·고베 아이돌, 창 64일).
TD_KEYWORDS = ("梅田", "心斎橋", "なんば", "難波", "大阪", "堺", "アメリカ村", "京セラドーム", "新大阪", "江坂",
               "十三", "神戸", "北堀江",
               # --- 도쿄 확장 (2026-12-27 1차) — 핵심 도시어 8개 ---
               "渋谷", "新宿", "池袋", "秋葉原", "下北沢", "東京", "恵比寿", "品川",
               # --- 도쿄 2차 대확장 (2026-12-27) — 도시어 추가 15개(조사 실측: 고유 296건, +182건) ---
               "五反田", "六本木", "上野", "中野", "高円寺", "吉祥寺", "代官山", "神田",
               "水道橋", "高田馬場", "目黒", "赤坂", "大塚", "横浜", "川崎")
TD_VENUE_KEYWORDS = ("BananaHall", "バナナホール", "BANGBOO", "amHALL", "アムホール", "Zeela", "ODYSSEY",
                     "SUNHALL", "VARON", "CLAPPER", "SHOVEL", "PANHEAD", "CONPASS", "JANUS", "FANJ", "BEYOND",
                     "DROP", "MUSE", "Hatch", "ANIMA", "サウンドノート", "月世界", "2nd LINE",
                     "LIVE SQUARE", "ROCKTOWN", "GORILLA", "SOMA",
                     # 2026-12-26: 회장명 표기가 'FANJ'·'FANJtwice'·'FANJ twice'·'心斎橋Fanj twice'·
                     # 'アメリカ村 FANJ twice' 로 갈려 한 표기만 물으면 같은 공연이 20건 상한 밖으로 밀린다
                     # (dcandy13 2027-01-14 · ムゲン・Q・パーク 2027-01-16 이 그 예). 표기·권역별로 따로 물어
                     # 각자의 20건 창을 쓰게 한다. 주요 하우스도 '지역명+회장명' 표기(梅田BANGBOO 등)를 같은 이유로 더한다.
                     "FANJ twice", "FANJtwice", "心斎橋FANJ", "アメリカ村FANJ",
                     "梅田BANGBOO", "梅田amHALL", "梅田Zeela", "心斎橋SUNHALL", "心斎橋VARON",
                     "LIVE SQUARE 2nd LINE", "心斎橋ROCKTOWN", "アメリカ村BEYOND", "心斎橋CONPASS", "心斎橋PANHEAD",
                     # --- 도쿄 확장 (2026-12-27 1차) — 도쿄 직수집 5회장 ---
                     "Zirco Tokyo", "SHIBUYA DESEO", "恵比寿CreAto", "白金高輪SELENE", "池袋リヴォイス",
                     # --- 도쿄 2차 대확장 (2026-12-27) — 도쿄 주요 회장명 32개 전면 개방 ---
                     "Spotify O-EAST", "O-WEST", "O-Crest", "O-nest", "duo MUSIC EXCHANGE", "WWW",
                     "SHIBUYA RING", "SHIBUYA DIVE", "新宿MARZ", "新宿LOFT", "新宿ReNY", "新宿HEIST",
                     "新宿club SCIENCE", "池袋BlackHole", "秋葉原CLUB GOODMAN", "上野音横丁", "大塚Hearts",
                     "下北沢シャングリラ", "下北沢レッグ", "LOFT HEAVEN", "Star Lounge", "Club Malcolm",
                     "GARRET udagawa", "GRIT at Shibuya", "渋谷近未来会館", "AKIBAカルチャーズ劇場",
                     "神田スクエアホール", "神田明神ホール", "渋谷REX", "恵比寿LIQUIDROOM", "WOMB LIVE",
                     "Veats Shibuya",
                     # 2857b36(도쿄 확장 병렬화)에서 이미 쓰던 도쿄 회장명 8개도 그대로 유지한다.
                     "harevutai", "TwinBox", "秋葉原ZEST", "GOTANDA G", "HOLIDAY SHINJUKU",
                     "新宿ANTIKNOCK", "SHIBUYA CYCLONE", "渋谷Milkyway")
TIGET_KEYWORDS = (("アイドル", "対バン", "生誕", "定期公演", "ワンマン", "アイドルフェス")
                  + FANMEET_KEYWORDS + ROOKIE_KEYWORDS)
# TicketDive 무료 라이브 키워드 (2026-12-27) — 押忍フェス는 지방 투어 포함 아이돌 페스(9건 중 8건 신규),
# 無銭은 '入場無料·무료 라이브' 표기(도쿄권 7건). LivePocket word 검색은 폴백이라 효과가 없어 넣지 않는다.
TD_FREE_KEYWORDS = ("押忍フェス", "無銭")
# TicketDive 검색 키워드 — 지역 + 회장명 + 팬 접촉형 + 신인·데뷔 + 무료 라이브(2026-12-27). 중복 키워드는 한 번만 보낸다.
TD_SEARCH_KEYWORDS = _dedupe_keywords(TD_KEYWORDS, TD_VENUE_KEYWORDS, FANMEET_KEYWORDS, ROOKIE_KEYWORDS,
                                      TD_FREE_KEYWORDS)

# TicketDive 검색만 따로 쓰는 짧은 TTL 캐시. 포털 전체 캐시(12시간)가 신선한 동안에도
# 판매 공개와 동시에 검색에 올라온 공연을 1시간 안에 잡는다.
# 2026-12-26 dcandy13: TicketDive 공개(release) 22:00 JST, 직전 포털 수집 19:10 → 12시간 캐시에 막혀 누락.
TD_SEARCH_CACHE_REL = os.path.join("data", "idol_ticketdive_search_cache.json")
TD_SEARCH_TTL_HOURS = 1.0


def collect_ticketdive(today: datetime.date, regions, long_horizon: int, team_names: set = None) -> tuple:
    """TicketDive 검색(SSR JSON) — 지역 키워드 + 회장명(변형 표기 포함) + 팬 접촉형 + 신인·데뷔. (records, stats).

    2026-12-27 도쿄 2차 대확장: 도쿄 키워드 47개를 더해 115키워드 — ThreadPool(6,
    호스트별 동시 3)로 병렬 요청한다(스레드마다 슬립 0.4초).
    """
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
    out = []
    if team_names is None:
        team_names = _load_team_names()
    matcher = _load_team_matcher()
    import urllib.parse as _up

    def _one(kw):
        try:
            text = http_get_limited("https://ticketdive.com/search?q=" + _up.quote(kw), timeout=20)
            time.sleep(0.4)
            return kw, parse_ticketdive_search(text, today, long_horizon, regions), None
        except Exception as exc:  # noqa: BLE001
            return kw, None, type(exc).__name__

    results = map_parallel(_one, TD_SEARCH_KEYWORDS, workers=FETCH_WORKERS)
    for kw, got, err in results:
        if err is not None:
            st["pages_failed"] += 1
            st.setdefault("errors", []).append("%s %s" % (kw, err))
            continue
        st["pages_ok"] += 1
        st["records"] += len(got)
        for r in got:
            text2 = r["title"] + " " + " ".join(r.get("lineup") or [])
            if is_idol_relevant(text2, team_names):
                out.append(r)
                st["kept"] += 1
            elif kw in FANMEET_KEYWORDS and is_fanmeet_idol(r, team_names=team_names):
                # 악수회·사인회·물관회 — 팬 접촉형 키워드만으로는 받지 않고 팀·강한 아이돌 근거가 있을 때만.
                out.append(r)
                st["kept"] += 1
            elif kw in ROOKIE_KEYWORDS and is_rookie_idol(r, matcher=matcher, team_names=team_names):
                # 신인·데뷔 — 기념(周年)·新衣装·1st TOUR 는 신인 공연이 아니므로 받지 않는다.
                out.append(r)
                st["kept"] += 1
    return out, st


def load_ticketdive_search(today: datetime.date, regions, cache_path: str, now: datetime.datetime,
                           long_horizon: int, team_names: set = None, ttl_hours: float = None,
                           force: bool = False) -> tuple:
    """TicketDive 검색 결과를 짧은 TTL(기본 1시간) 캐시로 읽는다. (records, stats, cache_text|None).

    - 캐시가 신선하면 네트워크 없이 재사용하고 cache_text 는 None.
    - 새로 받으면 cache_text(저장용 텍스트)를 돌려준다.
    - 전부 실패(pages_ok=0)하면 직전 캐시 기록을 그대로 쓴다 — 빈 목록으로 덮어쓰지 않는다.
    """
    if ttl_hours is None:
        ttl_hours = TD_SEARCH_TTL_HOURS
    ent = _cache_load(cache_path).get("search")
    last_iso = (today + datetime.timedelta(days=long_horizon)).isoformat()

    def _usable(records):
        return [r for r in (records or [])
                if isinstance(r, dict) and today.isoformat() <= str(r.get("date") or "") <= last_iso]

    if not force and _cache_fresh(ent, now, ttl_hours):
        recs = _usable((ent or {}).get("records"))
        apply_cached_portal_prices(recs)
        st = {"status": "cached", "pages_ok": 0, "pages_failed": 0, "records": len(recs),
              "kept": len(recs), "fetchedAt": (ent or {}).get("fetchedAt")}
        return recs, st, None
    recs, st = collect_ticketdive(today, regions, long_horizon, team_names)
    st["status"] = "collected"
    if st.get("pages_ok", 0) <= 0 and isinstance(ent, dict) and ent.get("records"):
        prev = _usable(ent.get("records"))
        apply_cached_portal_prices(prev)
        st["status"] = "failed_keep_previous"
        return prev, st, None
    apply_cached_portal_prices(recs)
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"),
           "entries": {"search": {"fetchedAt": now.isoformat(timespec="seconds"), "records": recs}}}
    return recs, st, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def collect_tower_shibuya(today: datetime.date, long_horizon: int, matcher: dict = None) -> tuple:
    """タワーレコード渋谷店 S3 JSON — 이번 달·다음 달 2 GET. (records, stats)."""
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "posts": 0, "missing_months": 0}
    out = []
    y, m = today.year, today.month
    months = [(y, m)]
    m2 = m + 1
    y2 = y
    if m2 == 13:
        m2, y2 = 1, y + 1
    months.append((y2, m2))
    for (yy, mm) in months:
        url = TW_S3_URL % (yy, mm)
        try:
            text = http_get(url, timeout=25)
            st["pages_ok"] += 1
        except Exception as exc:  # noqa: BLE001
            if getattr(exc, "code", None) == 404:
                st["missing_months"] += 1  # 아직 등록 전인 달 — 오류가 아니다
            else:
                st["pages_failed"] += 1
                st.setdefault("errors", []).append("%04d-%02d %s" % (yy, mm, type(exc).__name__))
            time.sleep(0.3)
            continue
        try:
            doc = json.loads(text)
        except Exception:  # noqa: BLE001
            st["pages_failed"] += 1
            st.setdefault("errors", []).append("%04d-%02d json" % (yy, mm))
            continue
        for rec in parse_tower_shibuya_posts(doc, today, long_horizon):
            st["posts"] += 1
            if is_tower_shibuya_idol(rec, matcher):
                rec.pop("cats", None)
                out.append(rec)
                st["kept"] += 1
        time.sleep(0.3)
    st["records"] = st["posts"]
    return out, st


def collect_riverplace(today: datetime.date, long_horizon: int) -> tuple:
    """湊町リバープレイス プラザ1/3 목록 2 GET. (records, stats)."""
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
    out = []
    for _key, venue, url in RV_PLAZAS:
        try:
            text = http_get(url, timeout=25)
            st["pages_ok"] += 1
        except Exception as exc:  # noqa: BLE001
            st["pages_failed"] += 1
            st.setdefault("errors", []).append("%s %s" % (venue, type(exc).__name__))
            time.sleep(0.4)
            continue
        got = parse_riverplace_list(text, venue, today, long_horizon)
        st["kept"] += len(got)
        out.extend(got)
        time.sleep(0.4)
    st["records"] = st["kept"]
    return out, st


def collect_qs_mall(site: str, venue_name: str, list_url: str, source: str,
                    today: datetime.date, long_horizon: int) -> tuple:
    """큐즈몰 목록 1 GET + 芸能 상세 각 1 GET. (records, stats)."""
    st = {"pages_ok": 0, "pages_failed": 0, "cards": 0, "candidates": 0, "detail_ok": 0,
          "records": 0, "kept": 0}
    out = []
    try:
        text = http_get(list_url, timeout=25)
        st["pages_ok"] += 1
    except Exception as exc:  # noqa: BLE001
        st["pages_failed"] += 1
        st.setdefault("errors", []).append("list %s" % type(exc).__name__)
        return out, st
    last = (today + datetime.timedelta(days=long_horizon)).isoformat()
    for card in parse_qs_event_list(text):
        st["cards"] += 1
        if card["category"] != "芸能":
            continue
        title = card["title"]
        if not title or _QS_NOISE_TITLE.search(title):
            continue  # ポスター·パネル展示 같은 전시는 라이브가 아니다
        href = card["href"]
        if href.startswith("/"):
            href = "https://qs-mall.jp" + href
        if not href.startswith("http"):
            continue
        st["candidates"] += 1
        try:
            dtext = http_get(href, timeout=25)
            st["pages_ok"] += 1
        except Exception as exc:  # noqa: BLE001
            st["pages_failed"] += 1
            st.setdefault("errors", []).append("detail %s %s" % (href.rsplit("/", 1)[-1], type(exc).__name__))
            time.sleep(0.4)
            continue
        info = parse_qs_event_detail(dtext)
        time.sleep(0.4)
        if info["category"] and info["category"] != "芸能":
            continue
        d = info["date"]
        if not d or d < today.isoformat() or d > last:
            continue
        if not info["live"]:
            continue
        ttl = info["title"] or title
        if _NOT_IDOL.search(ttl) or _GOODS_ONLY.search(ttl) or is_non_idol_band_text(ttl + " " + title):
            continue
        rec = {"source": source, "date": d, "title": ttl, "venue": info["venue"] or venue_name,
               "lineup": [], "startTime": info["startTime"], "region": "osaka", "long": True,
               "detailUrl": href}
        if info["free"]:
            rec["price"] = "観覧無料"
            rec["walkIn"] = "ok"
            rec["walkInNoteJa"] = "観覧無料"
            rec["walkInNoteKo"] = "관람 무료"
        out.append(rec)
        st["detail_ok"] += 1
        st["kept"] += 1
    st["records"] = st["kept"]
    return out, st


def collect(today: datetime.date, regions=("osaka", "kobe"), long_horizon: int = 45,
            tiget_detail_budget: int = 40, now: datetime.datetime = None,
            tiget_detail_budget_tokyo: int = 134) -> tuple:
    """추가 소스 전체 수집. (records, report) — 소스별 실패 격리.

    report["cache_files"] 에 {상대경로: 텍스트} 가 담긴다(호출 측이 저장).
    """
    if now is None:
        now = datetime.datetime.now(JST)
    records = []
    report = {"sources": {}}
    team_names = _load_team_names()
    matcher = _load_team_matcher()
    last = today + datetime.timedelta(days=long_horizon)

    cache_files = {}

    # --- 소스 레인 병렬 실행 (2026-12-27 도쿄 2차 대확장) ------------------------------------
    # TicketDive·TIGET·회장 공식 스케줄·LivePocket·Eventernote 는 서로 다른 호스트라 동시에 돌린다.
    # 레인 내부는 ThreadPool(6) · 호스트별 동시 ≤3 · 전체 동시 요청 ≤8(http_get_limited).
    ym = []
    _y, _m = today.year, today.month
    for _ in range(3):
        ym.append((_y, _m))
        _m += 1
        if _m == 13:
            _y, _m = _y + 1, 1

    def _lane_ticketdive():
        records = []
        report = {"sources": {}}
        cache_files = {}
        # 1) TicketDive 검색(SSR JSON) — 지역 키워드 13개 + 회장명(변형 표기 포함) + 팬 접촉형 11개, 결과 20건/키워드 상한.
        #    결과를 짧은 TTL 캐시(data/idol_ticketdive_search_cache.json)에도 남겨, 포털 캐시가 신선한 동안
        #    load_portal_events 가 이 소스만 1시간 주기로 새로 읽는다.
        try:
            td_records, st, td_text = load_ticketdive_search(
                today, regions, os.path.join(BASE, TD_SEARCH_CACHE_REL), now, long_horizon,
                team_names=team_names, force=True)
            records.extend(td_records)
            if td_text is not None:
                cache_files[TD_SEARCH_CACHE_REL] = td_text
        except Exception as exc:  # noqa: BLE001
            st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "error": type(exc).__name__}
        report["sources"]["ticketdive"] = st

        return records, report["sources"], cache_files

    def _lane_tiget():
        records = []
        report = {"sources": {}}
        cache_files = {}
        # 2) TIGET 검색(HTML) + 상세(회장·시간) — 2026-12-27 2차 대확장: 키워드당 1~2페이지(도쿄 후보 134),
        #    도쿄 상세 예산 전면 개방(기본 134) · 검색/상세 모두 ThreadPool(6, 호스트 동시 ≤3).
        st = {"pages_ok": 0, "pages_failed": 0, "cards": 0, "candidates": 0, "detail_ok": 0, "records": 0}
        try:
            import urllib.parse as _up
            cands = {}
            search_tasks = [(kw, page) for kw in TIGET_KEYWORDS for page in (1, 2)]

            def _search(item):
                kw, page = item
                url = "https://tiget.net/events?q%%5Bwords%%5D=%s&sort=play_date%s" % (
                    _up.quote(kw), ("&page=%d" % page) if page > 1 else "")
                try:
                    text = http_get_limited(url, timeout=20)
                    time.sleep(0.4)
                    return kw, page, parse_tiget_list(text, today, long_horizon, regions), None
                except Exception as exc:  # noqa: BLE001
                    return kw, page, None, type(exc).__name__

            for kw, page, got, err in map_parallel(_search, search_tasks, workers=FETCH_WORKERS):
                if err is not None:
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append("%s p%d %s" % (kw, page, err))
                    continue
                st["pages_ok"] += 1
                st["cards"] += len(got)
                for r in got:
                    text2 = r["title"] + " " + " ".join(r.get("lineup") or [])
                    if (is_idol_relevant(text2, team_names) or (kw in FANMEET_KEYWORDS
                                                               and is_fanmeet_idol(r, team_names=team_names))
                            or (kw in ROOKIE_KEYWORDS
                                and is_rookie_idol(r, matcher=matcher, team_names=team_names))):
                        cands.setdefault(r["tigetId"], r)
            st["candidates"] = len(cands)
            # 도쿄 확장(2026-12-27): 상세 예산을 도쿄와 따로 쓰게 나눈다 — 도쿄 후보가 오사카 몫(40건)을 밀지 않는다.
            cand_list = list(cands.values())
            detail_queue = ([r for r in cand_list if r.get("region") != "tokyo"][:tiget_detail_budget]
                            + [r for r in cand_list if r.get("region") == "tokyo"][:tiget_detail_budget_tokyo])
            st["candidates_tokyo"] = sum(1 for r in cand_list if r.get("region") == "tokyo")
            st["detail_planned"] = len(detail_queue)

            def _detail(r):
                if not r.get("date"):
                    return r, None, None
                try:
                    dtext = http_get_limited(r["detailUrl"], timeout=20)
                    time.sleep(0.4)
                    return r, parse_tiget_detail(dtext), None
                except Exception as exc:  # noqa: BLE001
                    return r, None, type(exc).__name__

            for r, info, err in map_parallel(_detail, detail_queue, workers=FETCH_WORKERS):
                if not r.get("date"):
                    continue
                if err is not None:
                    st.setdefault("errors", []).append("detail %s %s" % (r["tigetId"], err))
                    continue
                st["detail_ok"] += 1
                if info.get("venue"):
                    r["venue"] = info["venue"]
                if info.get("openTime"):
                    r["openTime"] = info["openTime"]
                if info.get("startTime"):
                    r["startTime"] = info["startTime"]
                    r["timeText"] = "START %s" % info["startTime"]
                if info.get("ticketSales"):
                    r["ticketSales"] = info["ticketSales"]
                if info.get("ticketSaleStart"):
                    r["ticketSaleStart"] = info["ticketSaleStart"]
                if info.get("priceText") and not r.get("price"):
                    r["price"] = info["priceText"]
                for k in ("walkIn", "walkInNoteJa", "walkInNoteKo"):
                    if info.get(k):
                        r[k] = info[k]
                if not r.get("venue"):
                    continue
                if _NOT_IDOL.search(r["venue"]):
                    continue
                records.append(r)
                st["records"] += 1
        except Exception as exc:  # noqa: BLE001
            st["error"] = type(exc).__name__
        report["sources"]["tiget"] = st

        return records, report["sources"], cache_files

    def _lane_official():
        records = []
        report = {"sources": {}}
        cache_files = {}
        # 3) 회장 공식 스케줄
        ym = []
        y, m = today.year, today.month
        for _ in range(3):
            ym.append((y, m))
            m += 1
            if m == 13:
                y, m = y + 1, 1

        def _run(key, fn, label):
            s = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
            for rec in fn(s):
                s["records"] += 1
                if (is_idol_relevant(rec.get("_text", "") + " " + rec.get("title", ""), team_names, strict=True)
                        or is_fanmeet_idol(rec, team_names=team_names)):
                    rec.pop("_text", None)
                    records.append(rec)
                    s["kept"] += 1
            if s["kept"] or s["records"]:
                s["venue"] = label
            report["sources"][key] = s

        def gorilla(s):
            got = []
            for (yy, mm) in ym:
                try:
                    t = http_get_limited("https://gorillahall.jp/archives/schedule-date/%d-%d" % (yy, mm), timeout=20)
                    s["pages_ok"] += 1
                    got.extend(parse_gorilla_month(t, yy, mm))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.4)
            return got
        _run("gorilla", gorilla, "GORILLA HALL OSAKA")

        def zepp(slug, venue, source):
            def _f(s):
                got = []
                for (yy, mm) in ym:
                    try:
                        t = http_get_limited("https://www.zepp.co.jp/hall/%s/schedule/?_y=%d&_m=%d" % (slug, yy, mm), timeout=20)
                        s["pages_ok"] += 1
                        got.extend(parse_zepp_month(t, venue, source=source))
                    except Exception:  # noqa: BLE001
                        s["pages_failed"] += 1
                    time.sleep(0.4)
                return got
            return _f
        _run("zepp_namba", zepp("namba", "Zepp Namba(OSAKA)", "zepp_namba"), "Zepp Namba")
        _run("zepp_bayside", zepp("osakabayside", "Zepp Osaka Bayside", "zepp_bayside"), "Zepp Osaka Bayside")

        def hatch(s):
            got = []
            for idx, (yy, mm) in enumerate(ym):
                try:
                    t = http_get_limited("https://www.namba-hatch.com/schedule.php?add=%d" % idx, timeout=20)
                    s["pages_ok"] += 1
                    got.extend(parse_namba_hatch(t, yy, mm))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.4)
            return got
        _run("namba_hatch", hatch, "なんばHatch")

        def sunhall(s):
            try:
                t = http_get_limited("https://sunhall.jp/events/event/", timeout=20)
                s["pages_ok"] += 1
                return parse_sunhall(t)
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
                return []
        _run("sunhall", sunhall, "心斎橋SUNHALL")

        def esaka(s):
            got = []
            for (yy, mm) in ym:
                try:
                    t = http_get_limited("http://www.muse-live.com/esaka/schedule.html?year=%d&month=%02d" % (yy, mm),
                                 timeout=20, encoding="shift_jis")
                    s["pages_ok"] += 1
                    got.extend(parse_esaka_muse(t, yy, mm))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.4)
            return got
        _run("esaka_muse", esaka, "ESAKA MUSE")

        def kyoto_muse(s):
            got = []
            for (yy, mm) in ym:
                try:
                    t = http_get_limited("http://www.muse-live.com/kyoto/liveschedule.html?year=%d&month=%02d" % (yy, mm),
                                 timeout=20, encoding="shift_jis")
                    s["pages_ok"] += 1
                    got.extend(parse_esaka_muse(
                        t, yy, mm, venue="KYOTO MUSE", source="kyoto_muse", region="other",
                        base_url="http://www.muse-live.com/kyoto/liveschedule.html"))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.4)
            return got
        _run("kyoto_muse", kyoto_muse, "KYOTO MUSE")

        def kobe_world(s):
            got = []
            for (yy, mm) in ym:
                try:
                    t = http_get_limited("https://www.kobe-spokyo.jp/world-kobe/cal_event?ym=%04d%02d" % (yy, mm), timeout=20)
                    s["pages_ok"] += 1
                    got.extend(parse_kobe_world(t, yy, mm))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.4)
            return got
        _run("kobe_world", kobe_world, "神戸ワールド記念ホール")

        return records, report["sources"], cache_files

    def _lane_livepocket():
        records = []
        report = {"sources": {}}
        cache_files = {}
        # 4) LivePocket 메인 검색(SSR 카드) + 상세 JSON-LD(24h 캐시·회당 예산)
        #    2026-12-27 2차 대확장: 도쿄 상세 397건 전면 개방 + 도도부현/키워드 병렬(호스트당 3).
        st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0,
              "details_cached": 0, "details_fetched": 0, "details_failed": 0}
        try:
            import urllib.parse as _up
            lp_records = []
            for pref, pregion in LP_PREFS:
                # 요청 권역(regions) 밖의 도도부현은 묻지 않는다(京都府=other 는 기존대로 묻는다).
                if regions and pregion not in regions and pregion != "other":
                    continue
                if pregion == "tokyo":
                    # 도쿄는 53페이지 중 지평선 안 구간만 이진 탐색으로 골라 읽는다.
                    lp_records.extend(collect_livepocket_tokyo(pref, today, long_horizon, st, matcher))

            # 오사카·고베·교토 — 도도부현마다 페이지 루프(최대 12페이지)를 병렬로.
            def _pref_pages(item):
                pref, pregion = item
                local = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "errors": []}
                got = []
                page = 1
                while page <= LP_MAX_PAGES:
                    url = LP_SEARCH_URL % (_up.quote(LP_CATEGORY), _up.quote(pref), page)
                    try:
                        text = http_get_limited(url, timeout=20)
                        local["pages_ok"] += 1
                    except Exception as exc:  # noqa: BLE001
                        local["pages_failed"] += 1
                        local["errors"].append("livepocket %s p%d %s" % (pref, page, type(exc).__name__))
                        break
                    n_cards, mind = livepocket_page_state(text)
                    local["records"] += n_cards
                    for r in parse_livepocket_search(text, today, long_horizon, pregion):
                        if is_livepocket_idol(r, matcher):
                            got.append(r)
                            local["kept"] += 1
                    time.sleep(0.4)
                    if n_cards < LP_PAGE_SIZE or (mind and mind < today.isoformat()):
                        break
                    page += 1
                return got, local

            pref_tasks = [(pref, pregion) for pref, pregion in LP_PREFS if pregion != "tokyo"
                          and not (regions and pregion not in regions and pregion != "other")]
            for got, local in map_parallel(_pref_pages, pref_tasks, workers=FETCH_WORKERS):
                lp_records.extend(got)
                merge_source_stats(st, local)

            # 악수회·사인회·물관회 등 팬 접촉형 키워드 검색 (2026-12-26 세나님 승인).
            # 신인·데뷔 키워드(2026-12-27)도 같은 word 검색으로 묻는다 — 요청한 도도부현만 받는다.
            # word 검색 결과에는 pref 가 다른 도시가 섞이므로 요청한 pref 와 같은 것만 받는다.
            word_tasks = []
            for kw in FANMEET_KEYWORDS + ROOKIE_KEYWORDS:
                for pref, pregion in LP_PREFS:
                    if regions and pregion not in regions and pregion != "other":
                        continue
                    if pregion == "tokyo" and kw not in ROOKIE_KEYWORDS:
                        # 도쿄는 신인·데뷔 키워드 6개만(20→6요청). 팬 접촉형 도쿄는 TicketDive·TIGET 가 메운다.
                        continue
                    word_tasks.append((kw, pref, pregion))

            def _word(item):
                kw, pref, pregion = item
                url = LP_WORD_SEARCH_URL % (_up.quote(LP_CATEGORY), _up.quote(kw), _up.quote(pref))
                try:
                    text = http_get_limited(url, timeout=20)
                except Exception as exc:  # noqa: BLE001
                    return [], {"pages_failed": 1,
                                "errors": ["livepocket word %s %s %s" % (kw, pref, type(exc).__name__)]}
                time.sleep(0.4)
                got = []
                for r in parse_livepocket_search(text, today, long_horizon, pregion):
                    if (r.get("venuePrefecture") or "") != pref:
                        continue
                    if is_fanmeet_idol(r, matcher=matcher) or (
                            kw in ROOKIE_KEYWORDS and is_rookie_idol(r, matcher=matcher, team_names=team_names)):
                        got.append(r)
                return got, {"pages_ok": 1, "word_pages": 1, "kept": len(got)}

            for got, local in map_parallel(_word, word_tasks, workers=FETCH_WORKERS):
                lp_records.extend(got)
                merge_source_stats(st, local)

            dstats, lp_cache_text = apply_livepocket_details(
                lp_records, os.path.join(BASE, LP_CACHE_REL), now, budget=LP_DETAIL_BUDGET,
                budget_tokyo=LP_DETAIL_BUDGET_TOKYO)
            st["details_cached"] = dstats["cached"]
            st["details_fetched"] = dstats["fetched"]
            st["details_fetched_tokyo"] = dstats.get("fetched_tokyo", 0)
            st["details_failed"] = dstats["failed"]
            records.extend(lp_records)
            cache_files[LP_CACHE_REL] = lp_cache_text
        except Exception as exc:  # noqa: BLE001
            st["error"] = type(exc).__name__
        report["sources"]["livepocket"] = st

        return records, report["sources"], cache_files

    def _lane_eventernote():
        records = []
        report = {"sources": {}}
        cache_files = {}
        # 5) Eventernote — 장소 + 오사카 월 검색 + **도쿄는 하루 1요청(limit=100) 일별 검색**
        #    2026-12-27 2차 대확장: 도쿄는 day+limit=100 으로 창 전체(오늘~+64일)를 일별로 받고,
        #    도쿄 장소·월·키워드 검색은 일별 검색이 전부 덮으므로 건너뛴다(중복 요청 삭제).
        st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
        try:
            en_records = []
            tokyo_day = not regions or "tokyo" in regions

            # (a) 장소 페이지 — 오사카·고베·교토 등. 도쿄 장소는 일별 검색이 덮는다.
            place_tasks = []
            for pid, vname, pregion in EVENTENTERNOTE_PLACES:
                if regions and pregion not in regions:
                    continue
                if tokyo_day and pregion == "tokyo":
                    continue
                place_tasks.append((pid, vname, pregion))

            def _place(item):
                pid, vname, pregion = item
                local = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "errors": []}
                got = []
                page = 1
                while page <= EN_PLACE_MAX_PAGES:
                    url = "https://www.eventernote.com/places/%d/events?limit=30&page=%d" % (pid, page)
                    try:
                        text = http_get_limited(url, timeout=20)
                        local["pages_ok"] += 1
                    except Exception as exc:  # noqa: BLE001
                        local["pages_failed"] += 1
                        local["errors"].append("eventernote place %d p%d %s" % (pid, page, type(exc).__name__))
                        break
                    rows = _eventernote_rows(text, venue_fallback=vname)
                    local["records"] += len(rows)
                    for r in parse_eventernote_events(text, today, long_horizon, pregion, venue_fallback=vname):
                        if is_eventernote_idol(r, matcher):
                            got.append(r)
                            local["kept"] += 1
                    dates = [r["date"] for r in rows if r.get("date")]
                    time.sleep(0.4)
                    if len(rows) < EN_PAGE_SIZE or not dates or min(dates) < today.isoformat():
                        break
                    page += 1
                return got, local

            for got, local in map_parallel(_place, place_tasks, workers=FETCH_WORKERS):
                en_records.extend(got)
                merge_source_stats(st, local)

            # (b) 오사카 월 검색(이번 달·다음 2개월, 30행×최대 8p) — 월 단위 병렬.
            month_tasks = []
            for (yy, mm) in ym:
                if regions and "osaka" not in regions:
                    continue
                month_tasks.append((yy, mm, EVENTENTERNOTE_OSAKA_PREF, "osaka"))

            def _month(item):
                yy, mm, pref_id, pregion = item
                local = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "errors": []}
                got = []
                page = 1
                while page <= EN_MONTH_MAX_PAGES:
                    url = ("https://www.eventernote.com/events/search?keyword=&year=%d&month=%d"
                           "&prefecture_id=%d&limit=30&page=%d") % (yy, mm, pref_id, page)
                    try:
                        text = http_get_limited(url, timeout=20)
                        local["pages_ok"] += 1
                    except Exception as exc:  # noqa: BLE001
                        local["pages_failed"] += 1
                        local["errors"].append("eventernote %04d-%02d p%d %s" % (yy, mm, page, type(exc).__name__))
                        break
                    rows = _eventernote_rows(text)
                    local["records"] += len(rows)
                    for r in parse_eventernote_events(text, today, long_horizon, pregion):
                        if is_eventernote_idol(r, matcher):
                            got.append(r)
                            local["kept"] += 1
                    dates = [r["date"] for r in rows if r.get("date")]
                    time.sleep(0.4)
                    if len(rows) < EN_PAGE_SIZE or not dates or min(dates) < today.isoformat():
                        break
                    page += 1
                return got, local

            for got, local in map_parallel(_month, month_tasks, workers=FETCH_WORKERS):
                en_records.extend(got)
                merge_source_stats(st, local)

            # (c) 도쿄 — 하루 1요청(year&month&day&prefecture_id=13&limit=100). 창 전체(오늘~+long_horizon)를 일별로.
            day_tasks = []
            if tokyo_day:
                for i in range(0, long_horizon + 1):
                    day_tasks.append(today + datetime.timedelta(days=i))

            def _day(d):
                local = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "errors": []}
                got = []
                page = 1
                while page <= EN_DAY_TOKYO_MAX_PAGES:
                    url = ("https://www.eventernote.com/events/search?year=%d&month=%d&day=%d"
                           "&prefecture_id=%d&limit=%d&page=%d") % (
                        d.year, d.month, d.day, EVENTENTERNOTE_TOKYO_PREF, EN_DAY_LIMIT, page)
                    try:
                        text = http_get_limited(url, timeout=20)
                        local["pages_ok"] += 1
                    except Exception as exc:  # noqa: BLE001
                        local["pages_failed"] += 1
                        local["errors"].append("eventernote tokyo day %s p%d %s" % (d.isoformat(), page, type(exc).__name__))
                        break
                    rows = _eventernote_rows(text)
                    local["records"] += len(rows)
                    for r in parse_eventernote_events(text, today, long_horizon, "tokyo"):
                        if is_eventernote_idol(r, matcher):
                            got.append(r)
                            local["kept"] += 1
                    time.sleep(0.4)
                    if len(rows) < EN_DAY_LIMIT:
                        break
                    page += 1
                return got, local

            for got, local in map_parallel(_day, day_tasks, workers=FETCH_WORKERS):
                en_records.extend(got)
                merge_source_stats(st, local)

            # (d) 악수회·사인회·물관회 등 팬 접촉형 키워드 검색 (오사카·효고) — 2026-12-26 세나님 승인.
            #     도쿄는 (c) 일별 검색이 그날 도쿄 전체를 덮으므로 키워드 검색을 하지 않는다.
            #     Eventernote 검색은 날짜 내림차순이라 오늘보다 이른 날이 나올 때까지 페이징한다.
            import urllib.parse as _up
            word_tasks = []
            for kw in FANMEET_KEYWORDS:
                for pref_id, pregion in ((EVENTENTERNOTE_OSAKA_PREF, "osaka"), (EVENTENTERNOTE_HYOGO_PREF, "kobe")):
                    if regions and pregion not in regions:
                        continue
                    word_tasks.append((kw, pref_id, pregion))

            def _word(item):
                kw, pref_id, pregion = item
                local = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0, "word_pages": 0, "errors": []}
                got = []
                page = 1
                while page <= EN_WORD_MAX_PAGES:
                    url = ("https://www.eventernote.com/events/search?keyword=%s"
                           "&prefecture_id=%d&limit=30&page=%d") % (_up.quote(kw), pref_id, page)
                    try:
                        text = http_get_limited(url, timeout=20)
                        local["pages_ok"] += 1
                    except Exception as exc:  # noqa: BLE001
                        local["pages_failed"] += 1
                        local["errors"].append("eventernote word %s %d p%d %s" % (kw, pref_id, page, type(exc).__name__))
                        break
                    local["word_pages"] += 1
                    rows = _eventernote_rows(text)
                    local["records"] += len(rows)
                    for r in parse_eventernote_events(text, today, long_horizon, pregion):
                        if is_eventernote_idol(r, matcher) or is_eventernote_fanmeet_idol(r, matcher):
                            got.append(r)
                            local["kept"] += 1
                    dates = [r["date"] for r in rows if r.get("date")]
                    time.sleep(0.4)
                    if len(rows) < EN_PAGE_SIZE or not dates or min(dates) < today.isoformat():
                        break
                    page += 1
                return got, local

            for got, local in map_parallel(_word, word_tasks, workers=FETCH_WORKERS):
                en_records.extend(got)
                merge_source_stats(st, local)

            # 장소 페이지·월 검색·일별 검색에 같은 event id 가 나올 수 있어 한 번만 남긴다.
            seen_en = set()
            uniq_en = []
            for r in en_records:
                if r.get("enId") in seen_en:
                    continue
                seen_en.add(r.get("enId"))
                uniq_en.append(r)
            st["kept"] = len(uniq_en)
            records.extend(uniq_en)
        except Exception as exc:  # noqa: BLE001
            st["error"] = type(exc).__name__
        report["sources"]["eventernote"] = st

        return records, report["sources"], cache_files

    lanes = (("ticketdive", _lane_ticketdive), ("tiget", _lane_tiget),
             ("official", _lane_official), ("livepocket", _lane_livepocket),
             ("eventernote", _lane_eventernote))
    with ThreadPoolExecutor(max_workers=len(lanes)) as pool:
        futs = [(name, pool.submit(fn)) for name, fn in lanes]
        for name, fut in futs:
            try:
                lane_records, lane_sources, lane_cache = fut.result()
            except Exception as exc:  # noqa: BLE001 - 레인 하나 실패해도 나머지로 계속
                report["sources"][name] = {"records": 0, "error": type(exc).__name__}
                continue
            report["sources"].update(lane_sources)
            records.extend(lane_records)
            cache_files.update(lane_cache)

    # 6) LiveFans — 회장 6곳 '開催予定'(24h TTL 캐시·단일 스레드)
    try:
        lf_records, lf_st, lf_cache_text = collect_livefans(
            today, long_horizon, os.path.join(BASE, LF_CACHE_REL), now, matcher)
        report["sources"]["livefans"] = lf_st
        records.extend(lf_records)
        cache_files[LF_CACHE_REL] = lf_cache_text
    except Exception as exc:  # noqa: BLE001
        report["sources"]["livefans"] = {"records": 0, "error": type(exc).__name__}

    # 7) タワーレコード渋谷店 공식 S3 JSON — 이번 달·다음 달 2 GET (도쿄).
    if not regions or "tokyo" in regions:
        try:
            tw_records, tw_st = collect_tower_shibuya(today, long_horizon, matcher)
            report["sources"]["tower_shibuya"] = tw_st
            records.extend(tw_records)
        except Exception as exc:  # noqa: BLE001
            report["sources"]["tower_shibuya"] = {"records": 0, "error": type(exc).__name__}
    else:
        report["sources"]["tower_shibuya"] = {"skipped": True, "records": 0}

    # 8) 湊町リバープレイス プラザ1/3 로그 — 2 GET (오사카).
    if not regions or "osaka" in regions:
        try:
            rv_records, rv_st = collect_riverplace(today, long_horizon)
            report["sources"]["riverplace"] = rv_st
            records.extend(rv_records)
        except Exception as exc:  # noqa: BLE001
            report["sources"]["riverplace"] = {"records": 0, "error": type(exc).__name__}
    else:
        report["sources"]["riverplace"] = {"skipped": True, "records": 0}

    # 9) あべの·もりのみや キューズモール — 목록 2 GET + 芸能 상세 (오사카).
    for site, venue_name, list_url, source in QS_MALLS:
        if regions and "osaka" not in regions:
            report["sources"][source] = {"skipped": True, "records": 0}
            continue
        try:
            qs_records, qs_st = collect_qs_mall(site, venue_name, list_url, source, today, long_horizon)
            report["sources"][source] = qs_st
            records.extend(qs_records)
        except Exception as exc:  # noqa: BLE001
            report["sources"][source] = {"records": 0, "error": type(exc).__name__}

    # 상세 캐시에 저장된 공식 가격(TicketDive·TIGET)을 검색 레코드의 빈 price 칸에만 채운다.
    apply_cached_portal_prices(records)
    report["cache_files"] = cache_files
    report["records_total"] = len(records)
    return records, report


# --------------------------------------------------------------------------- idolgenba ほかN組 상세 확장
def parse_idolgenba_detail_lineup(text: str) -> list:
    """idolgenba.com/events/<uuid> JSON-LD MusicEvent.performer → 전체 출연진 목록."""
    for m in re.finditer(r'<script type="application/ld\+json">(.*?)</script>', text or "", re.S):
        try:
            doc = json.loads(m.group(1))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(doc, dict) and doc.get("@type") == "MusicEvent":
            perf = doc.get("performer") or []
            names = []
            for p in perf if isinstance(perf, list) else [perf]:
                if isinstance(p, dict) and p.get("name"):
                    nm = _clean(str(p["name"]))
                    if nm and nm not in names:
                        names.append(nm)
            return names[:LINEUP_MAX]
    return []


def expand_idolgenba_lineups(records: list, budget: int = 40) -> dict:
    """카드에 'ほかN組 →' 로 잘린 출연진을 상세 페이지 JSON-LD 로 확장한다(호스트 동시 ≤3 병렬)."""
    st = {"truncated": 0, "fetched": 0, "failed": 0, "expanded": 0}
    todo = []
    for rec in records:
        url = rec.get("moreLineupUrl")
        if not url:
            continue
        st["truncated"] += 1
        if len(todo) >= budget:
            continue
        todo.append((rec, url))

    def _one(item):
        rec, url = item
        try:
            text = http_get_limited(url, timeout=20)
            time.sleep(0.8)
            return rec, parse_idolgenba_detail_lineup(text), None
        except Exception as exc:  # noqa: BLE001
            return rec, None, type(exc).__name__

    for rec, names, err in map_parallel(_one, todo, workers=FETCH_PER_HOST):
        if err is not None:
            st["failed"] += 1
            continue
        st["fetched"] += 1
        if names and len(names) > len(rec.get("lineup") or []):
            rec["lineup"] = names[:LINEUP_MAX]
            st["expanded"] += 1
    return st
