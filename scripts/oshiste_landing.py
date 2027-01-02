#!/usr/bin/env python3
"""오시스테 SEO 키워드 랜딩 페이지 생성기 — 장르(1순위) · 지역(2순위) 오사카 공연 랜딩.

- data/idol_planner_events.json 의 공개 이벤트(오사카)로 장르별·지역별·회장·오늘/주말 페이지를 렌더한다.
- 표준 라이브러리만 쓴다(0 크레딧, CI 에 추가 설치 없음).
- KO 기본 텍스트 + data-ko / data-ja 쌍(기존 페이지와 같은 JA/KO 토글 방식).
  KO 칸에는 일본어 문자 0건, JA 칸에는 한글 0건.
- 숙소·호실 번호·iCal·내부 수집 출처 문구는 넣지 않는다(sync_idol_stay.public_safety_violations 로 검사).
- 이벤트가 하나도 없는 페이지는 만들지 않는다(thin/doorway 방지).
"""
from __future__ import annotations

import datetime
import html
import json
import os
import re

import oshiste_event_end

BASE_URL = "https://oshiste.com/"
WEBSITE_ID = BASE_URL + "idol-stay.html#website"
SITE_DESC = ("오사카·도쿄·고베·나고야·후쿠오카 아이돌 공연 일정과 라이브 이벤트 주변 추천 숙소 빈방을 "
             "한 페이지에서 대조하는 공연·숙소 가이드")
OG_ALT = "오시스테 — 아이돌 · K-POP · 지하아이돌 · 라이브 가이드 / 推しステ — アイドル・K-POP・地下アイドル・ライブガイド"
OG_IMAGE = BASE_URL + "assets/og-image.png"
OG_IMAGE_JA = BASE_URL + "assets/og-image-ja.png"

# 일본어 전용 진입 페이지(@oshiste_jp 등 일본어 링크용) — <head>·OG/Twitter 전부 일본어, 한글 0건
JA_ENTRY_FILE = "osaka-today-ja.html"

# 상단 탭 바 '더보기 ▾' 토글 버튼(2026-12-29) — 모바일 3×2 그리드의 6번째 칸 (scripts/oshiste_rookies._hero_more_btn_html 와 같은 문구)
HERO_MORE_BTN_HTML = (
    '<button class="hero-board hero-more-btn" type="button" aria-expanded="false" aria-controls="hero-meta-more" '
    'data-ko="더보기 ▾" data-ja="もっと見る ▾" data-ko-more="더보기 ▾" data-ja-more="もっと見る ▾" '
    'data-ko-less="접기 ▴" data-ja-less="閉じる ▴">더보기 ▾</button>'
)
JA_ENTRY_TITLE = "推しステ · 今日の大阪アイドルライブ・公演日程"
JA_ENTRY_DESC = "今日・今週末の大阪アイドル＆K-POPのライブ日程と、会場アクセス・終電・周辺のおすすめ宿をまとめてチェック。"
JA_ENTRY_ALT = "推しステ（オシステ） — アイドル公演日程 × ライブ周辺のおすすめ宿"
JA_ENTRY_SITE_NAME = "推しステ（オシステ）"
GSC_TOKEN = "sYOV-07I9zbLm1mX8ibwmbPmfDalwxr930BxmKNOGNU"
GA_ID = "G-G7CJCNWMYN"
SITE_NAME = "오시스테 (推しステ)"
AUTHOR = "오시스테 (Oshiste)"

_WDAYS_KO = ("월", "화", "수", "목", "금", "토", "일")
_WDAYS_JA = ("月", "火", "水", "木", "金", "土", "日")

JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")

# 수집 출처 문구(카드 부제목에서 뺀다) — 옛 '자동 수집' 문구 + 2026-12-27 새 출처 표기(출처: X / 出典：X ·
# {회장} 공식 스케줄 / 公式スケジュール) 둘 다 카드 부제목으로 보여 주지 않는다.
_COLLECTOR_TOUR_RE = re.compile(
    r"포털\s*자동\s*수집|ポータル自動収集|아이돌라이브포타루|アイドルライブポータル|공식\s*스케줄\s*자동\s*수집|公式スケジュール自動収集"
    r"|^출처:|^出典：|공식\s*스케줄$|公式スケジュール$")


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def pa(ko, ja) -> str:
    """data-ko / data-ja 쌍 속성. 항상 두 속성을 함께 낸다."""
    return 'data-ko="%s" data-ja="%s"' % (esc(ko), esc(ja))


# 줄바꿈으로 `!`/`!!` 한 글자만 다음 줄에 떨어지지 않게 제목 표시용 문자열을 다듬는다(2027-01-01).
#   · `!`/`！` 앞에 WORD JOINER(U+2060)를 넣어 직전 글자와 한 덩어리로 묶는다(앞 공백은 뺀다).
#   · 제목이 `!`/`!!` 로 끝나고 마지막 두 낱말이 영문·숫자면 그 사이 공백을 NBSP 로 바꿔
#     `DEBUT LIVE!!` 같은 마무리 구를 통째로 줄바꿈한다.
_WORD_JOINER = "\u2060"
_NBSP = "\u00a0"


def protect_title(text) -> str:
    """제목 표시용 — 끝 `!`/`!!` 가 한 글자만 다음 줄로 떨어지지 않게 붙여 준다."""
    s = str(text or "")
    if not s:
        return s
    stripped = s.rstrip()
    m = re.search(r"([0-9A-Za-z][!-~]{0,20})\s+([0-9A-Za-z][!-~]{0,20}[!！]+)$", stripped)
    if m:
        s = stripped[:m.start()] + m.group(1) + _NBSP + m.group(2)
    s = re.sub(r"\s*([!！])", lambda mm: _WORD_JOINER + mm.group(1), s)
    return s


_TITLE_TRAIL_BANG_RE = re.compile(r"([0-9A-Za-z][!-~]{0,20})\s+([0-9A-Za-z][!-~]{0,20}[!！]+)$")
_TITLE_BANG_TOKEN_RE = re.compile(r"[0-9A-Za-z\u00c0-\u024f\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7a3☆♡_]+[!！]+")


def _title_units(text: str) -> int:
    """대략적인 표시 폭(전각 2 · 반각 1) — nowrap 로 묶어도 한 줄을 넘지 않을 길이인지 판단용."""
    n = 0
    for ch in text:
        o = ord(ch)
        wide = (0x1100 <= o <= 0x115F or 0x2E80 <= o <= 0xA4CF or 0xAC00 <= o <= 0xD7A3
                or 0xF900 <= o <= 0xFAFF or 0xFE30 <= o <= 0xFE4F or 0xFF00 <= o <= 0xFF60
                or 0xFFE0 <= o <= 0xFFE6)
        n += 2 if wide else 1
    return n


def title_nowrap_ranges(text) -> list:
    """제목에서 nowrap(<span class="nw">)로 묶을 [start, end) 구간 목록.

    - 제목이 `!`/`!!` 로 끝나고 마지막 두 낱말이 영문·숫자면 `DEBUT LIVE!!` 전체를 한 덩어리로.
    - 그 밖의 `!`/`！` 가 붙은 낱말(`UP!!`, `무료！`, `あんすっ!`)도 각각 한 덩어리로 묶는다.
    - 토막이 너무 길면(대략 전각 12자 초과) 묶지 않는다 — 좁은 화면에서 가로로 넘치지 않게.
    """
    s = re.sub(r"\s+([!！])", r"\1", str(text or ""))   # "안스 !" → "안스!"
    if not s.strip():
        return []
    stripped = s.rstrip()
    ranges = []
    trailing = None
    m = _TITLE_TRAIL_BANG_RE.search(stripped)
    if m:
        trailing = (m.start(), len(stripped))
        if _title_units(stripped[m.start():]) <= 24:
            ranges.append(trailing)
    for mm in _TITLE_BANG_TOKEN_RE.finditer(stripped):
        a, b = mm.start(), mm.end()
        if trailing and a >= trailing[0] and b <= trailing[1]:
            continue
        if _title_units(mm.group(0)) <= 24:
            ranges.append((a, b))
    ranges.sort()
    merged = []
    for a, b in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def protect_title_html(text) -> str:
    """제목 표시용 HTML — 끝 `!`/`!!` 가 붙은 낱말과 `DEBUT LIVE!!` 같은 마무리 구를
    <span class="nw">(white-space: nowrap)</span> 로 묶는다.

    WORD JOINER(U+2060)·NBSP 만으로는 Safari(WKWebView)의 `overflow-wrap: break-word` 가
    감탄부호 사이를 쪼개 `!` 한 글자가 다음 줄로 떨어졌다(IMG_5606). nowrap span 은 모든
    브라우저에서 줄바꿈을 막는다.
    """
    s = re.sub(r"\s+([!！])", r"\1", str(text or ""))
    if not s:
        return ""
    out, pos = [], 0
    for a, b in title_nowrap_ranges(s):
        out.append(esc(s[pos:a]))
        out.append('<span class="nw">%s</span>' % esc(s[a:b]))
        pos = b
    out.append(esc(s[pos:]))
    return "".join(out)


# --------------------------------------------------------------------------- 문장부호 외톨이 줄바꿈 방지 (2027-01-01)
#  iOS Safari(WKWebView)는 WORD JOINER(U+2060)를 무시하므로, 앞 낱말 + 뒤따르는 문장부호
#  (。 、 ！ ？ ! ? ） )) 를 <span class="nw">(white-space: nowrap)</span> 로 묶어
#  구두점이 다음 줄 맨 앞에 혼자 떨어지지 않게 한다(IMG_5626 · IMG_5624).
#  assets/team-card.js protectJaPunctHtml() 와 같은 규칙이다.
_PUNCT_NOWRAP_CHARS = "。、！？!?）)"
_PUNCT_NOWRAP_MAX_UNITS = 24


def punct_nowrap_ranges(text) -> list:
    """문장부호가 줄 맨 앞에 혼자 떨어지지 않게 앞 낱말과 묶을 [start, end) 구간 목록.

    앞 낱말은 공백·문장부호 전까지의 글자 뭉치에서 뒤쪽만(반각 24 단위 = 전각 12자 상당) 취하고
    문장부호 뭉침(！？ 등)까지 포함한다. 너무 길면 잘라서 좁은 화면 가로 넘침을 막는다.
    """
    s = str(text or "")
    ranges = []
    i, n = 0, len(s)
    while i < n:
        if s[i] not in _PUNCT_NOWRAP_CHARS:
            i += 1
            continue
        j = i
        while j < n and s[j] in _PUNCT_NOWRAP_CHARS:
            j += 1
        k = i
        while k > 0 and not s[k - 1].isspace() and s[k - 1] not in _PUNCT_NOWRAP_CHARS:
            k -= 1
        word = s[k:i]
        if word:
            room = _PUNCT_NOWRAP_MAX_UNITS - _title_units(s[i:j])
            if room < 2:
                room = 0
            if _title_units(word) > room:
                acc, m = 0, len(word)
                while m > 0:
                    add = _title_units(word[m - 1])
                    if acc + add > room:
                        break
                    acc += add
                    m -= 1
                word = word[m:]
            if word:
                ranges.append((i - len(word), j))
        i = j
    merged = []
    for a, b in ranges:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def protect_punct_html(text) -> str:
    """일반 텍스트 → 문장부호 보호 HTML(앞 낱말 + 문장부호 뭉침을 <span class="nw"> 로)."""
    s = str(text or "")
    if not s:
        return ""
    out, pos = [], 0
    for a, b in punct_nowrap_ranges(s):
        out.append(esc(s[pos:a]))
        out.append('<span class="nw">%s</span>' % esc(s[a:b]))
        pos = b
    out.append(esc(s[pos:]))
    return "".join(out)


# --------------------------------------------------------------------------- 날짜 표기

def _date(iso: str):
    try:
        return datetime.date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return None


def fmt_date_ko(iso: str) -> str:
    d = _date(iso)
    if not d:
        return str(iso or "")
    return "%d.%d.%d(%s)" % (d.year, d.month, d.day, _WDAYS_KO[d.weekday()])


def fmt_date_ja(iso: str) -> str:
    d = _date(iso)
    if not d:
        return str(iso or "")
    return "%d.%d.%d（%s）" % (d.year, d.month, d.day, _WDAYS_JA[d.weekday()])


def short_date_ko(iso: str) -> str:
    d = _date(iso)
    if not d:
        return str(iso or "")
    return "%d.%d(%s)" % (d.month, d.day, _WDAYS_KO[d.weekday()])


def short_date_ja(iso: str) -> str:
    d = _date(iso)
    if not d:
        return str(iso or "")
    return "%d.%d（%s）" % (d.month, d.day, _WDAYS_JA[d.weekday()])


def range_ko(start: str, end: str) -> str:
    s = fmt_date_ko(start)
    e = fmt_date_ko(end or start)
    return s if s == e else s + " – " + e


def range_ja(start: str, end: str) -> str:
    s = fmt_date_ja(start)
    e = fmt_date_ja(end or start)
    return s if s == e else s + " – " + e


def iso_clock(day: str, clock: str = "") -> str:
    day = str(day or "").strip()
    if not day:
        return ""
    m = re.match(r"^(\d{1,2}):(\d{2})$", str(clock or "").strip())
    if m and int(m.group(1)) <= 23 and int(m.group(2)) <= 59:
        return "%sT%02d:%02d:00+09:00" % (day, int(m.group(1)), int(m.group(2)))
    return day


# --------------------------------------------------------------------------- 이벤트 선택 규칙

def is_osaka(ev: dict) -> bool:
    return str(ev.get("region") or "") == "osaka"


def _venue_ja(ev: dict) -> str:
    return str(ev.get("venueJa") or "")


def _region_ja(ev: dict) -> str:
    return str(ev.get("regionJa") or "")


_SHINSAIBASHI_KEYS = (
    "アメ村", "アメリカ村", "心斎橋", "西心斎橋", "BEYOND", "DROP", "FANJ", "VARON", "CLAPPER",
    "SHOVEL", "ANIMA", "AtlantiQs", "PANHEAD", "SUNHALL", "サンホール", "KuRaGe", "JANUS",
    "OSAKA MUSE", "CYPRESS", "PARCO",
)
_UMEDA_KEYS = ("梅田", "うめだ", "茶屋町", "中崎")
_NAMBA_KEYS = ("難波", "なんば", "NAMBA", "ナンバ")


def match_shinsaibashi(ev: dict) -> bool:
    if not is_osaka(ev):
        return False
    vj = _venue_ja(ev)
    return _region_ja(ev) in ("アメ村", "心斎橋") or any(k in vj for k in _SHINSAIBASHI_KEYS)


def match_umeda(ev: dict) -> bool:
    if not is_osaka(ev):
        return False
    vj = _venue_ja(ev)
    return _region_ja(ev) == "梅田" or "梅田" in vj or any(k in vj for k in _UMEDA_KEYS)


def match_namba(ev: dict) -> bool:
    if not is_osaka(ev):
        return False
    vj = _venue_ja(ev)
    return _region_ja(ev) == "難波" or any(k in vj for k in _NAMBA_KEYS)


def match_beyond(ev: dict) -> bool:
    return is_osaka(ev) and "BEYOND" in _venue_ja(ev).upper()


def _cat_ko(ev: dict) -> str:
    return str(ev.get("catKo") or "")


# --------------------------------------------------------------------------- 페이지 정의 (장르 → 지역 순)

GENRE_PAGES = (
    {
        "file": "osaka-kpop.html", "key": "kpop", "kind": "genre", "query": "kpop",
        "priority": "0.9", "changefreq": "daily",
        "label_ko": "K-POP", "label_ja": "K-POP",
        "nav_ko": "K-POP", "nav_ja": "K-POP",
        "h1_ko": "오사카 K-POP 공연 일정", "h1_ja": "大阪 K-POP ライブ日程",
        "title": "오사카 K-POP 공연 일정 · 콘서트·라이브 오늘·주말 | 오시스테",
        "match": lambda ev: is_osaka(ev) and _cat_ko(ev) == "K-POP",
        "para2_ko": "공연 날짜·회장·시작 시각을 한 카드에 모았고, 회장 가이드가 있는 곳은 회장 이름을 누르면 가까운 역·출구·도보 시간을 볼 수 있어요. 도쿄·고베 등 다른 지역 일정은 공연 일정 페이지의 지역 필터에서 확인하세요.",
        "para2_ja": "公演日・会場・開演時間を1枚のカードにまとめ、会場ガイドがある会場は名前を押すと最寄駅・出口・徒歩時間を確認できます。東京・神戸など他の地域の日程は公演日程ページの地域フィルターからご覧ください。",
    },
    {
        "file": "osaka-jidol.html", "key": "jidol", "kind": "genre", "query": "jidol",
        "priority": "0.9", "changefreq": "daily",
        "label_ko": "일본 아이돌", "label_ja": "日本アイドル",
        "nav_ko": "일본아이돌", "nav_ja": "日本アイドル",
        "h1_ko": "오사카 일본 아이돌 공연 일정", "h1_ja": "大阪 日本アイドル ライブ日程",
        "title": "오사카 일본 아이돌 공연 일정 · 돔·아레나 오늘·주말 | 오시스테",
        "match": lambda ev: is_osaka(ev) and _cat_ko(ev) == "일본 아이돌",
        "para2_ko": "돔·아레나·홀에서 열리는 주요 그룹 공연을 날짜순으로 정리했어요. 회장 가이드가 있는 곳은 회장 이름을 눌러 가까운 역·출구·도보 시간을 확인하고, 다른 지역 일정은 공연 일정 페이지의 지역 필터에서 볼 수 있어요.",
        "para2_ja": "ドーム・アリーナ・ホールで行われる主要グループの公演を日付順にまとめました。会場ガイドがある会場は名前を押すと最寄駅・出口・徒歩時間を確認でき、他の地域の日程は公演日程ページの地域フィルターからご覧いただけます。",
    },
    {
        "file": "osaka-chika-idol.html", "key": "chika", "kind": "genre", "query": "chika",
        "priority": "0.9", "changefreq": "daily",
        "label_ko": "지하아이돌", "label_ja": "地下アイドル",
        "nav_ko": "지하아이돌", "nav_ja": "地下アイドル",
        "h1_ko": "오사카 지하아이돌 공연 일정", "h1_ja": "大阪 地下アイドル ライブ日程",
        "title": "오사카 지하아이돌 공연 일정 · 라이브하우스 오늘·주말 | 오시스테",
        "match": lambda ev: is_osaka(ev) and _cat_ko(ev) == "지하아이돌",
        "para2_ko": "아메리카무라·신사이바시·우메다의 라이브하우스에서 열리는 대밴·단독 공연을 날짜순으로 정리했어요. 회장 가이드가 있는 곳은 회장 이름을 눌러 가까운 역·출구·도보 시간을 확인하고, 다른 지역 일정은 공연 일정 페이지의 지역 필터에서 볼 수 있어요.",
        "para2_ja": "アメ村・心斎橋・梅田のライブハウスで行われる対バン・単独公演を日付順にまとめました。会場ガイドがある会場は名前を押すと最寄駅・出口・徒歩時間を確認でき、他の地域の日程は公演日程ページの地域フィルターからご覧いただけます。",
    },
    {
        "file": "osaka-artist.html", "key": "artist", "kind": "genre", "query": "artist",
        "priority": "0.9", "changefreq": "daily",
        "label_ko": "아티스트", "label_ja": "アーティスト",
        "nav_ko": "아티스트", "nav_ja": "アーティスト",
        "h1_ko": "오사카 아티스트 공연·페스티벌 일정", "h1_ja": "大阪 アーティスト ライブ・フェス日程",
        "title": "오사카 아티스트 공연·페스티벌 일정 오늘·주말 | 오시스테",
        "match": lambda ev: is_osaka(ev) and _cat_ko(ev) == "아티스트",
        "para2_ko": "페스티벌홀·오사카조 홀·그란큐브 오사카·인텍스 오사카 같은 홀과 페스티벌 회장의 일정을 날짜순으로 정리했어요. 회장 가이드가 있는 곳은 회장 이름을 눌러 가까운 역·출구·도보 시간을 확인하고, 다른 지역 일정은 공연 일정 페이지의 지역 필터에서 볼 수 있어요.",
        "para2_ja": "フェスティバルホール・大阪城ホール・グランキューブ大阪・インテックス大阪などホールやフェス会場の日程を日付順にまとめました。会場ガイドがある会場は名前を押すと最寄駅・出口・徒歩時間を確認でき、他の地域の日程は公演日程ページの地域フィルターからご覧いただけます。",
    },
    {
        "file": "osaka-oshi.html", "key": "oshi", "kind": "genre", "query": "oshi",
        "priority": "0.9", "changefreq": "daily",
        "label_ko": "오시카츠", "label_ja": "推し活",
        "nav_ko": "오시카츠", "nav_ja": "推し活",
        "h1_ko": "오사카 오시카츠 일정 · 팝업·성지순례", "h1_ja": "大阪 推し活 イベント日程",
        "title": "오사카 오시카츠 일정 · 팝업스토어·성지순례 | 오시스테",
        "match": lambda ev: is_osaka(ev) and _cat_ko(ev) == "오시카츠",
        "para2_ko": "팝업스토어·전망대 콜라보·전시처럼 오사카에서 만날 수 있는 오시카츠 일정을 날짜순으로 모았어요. 우메다·난바·신사이바시 일대의 장소를 지도 링크와 함께 확인하고, 다른 지역 일정은 공연 일정 페이지의 지역 필터에서 볼 수 있어요.",
        "para2_ja": "ポップアップストア・展望台コラボ・展示など、大阪で会える推し活イベントの日程を日付順にまとめました。梅田・難波・心斎橋エリアの場所を地図リンクと一緒に確認でき、他の地域の日程は公演日程ページの地域フィルターからご覧いただけます。",
    },
)

AREA_PAGES = (
    {
        "file": "shinsaibashi-idol.html", "key": "shinsaibashi", "kind": "area",
        "priority": "0.8", "changefreq": "daily",
        "area_ko": "신사이바시·아메무라", "area_ja": "心斎橋・アメ村",
        "nav_ko": "신사이바시·아메무라", "nav_ja": "心斎橋・アメ村",
        "h1_ko": "신사이바시·아메무라 아이돌 공연 일정", "h1_ja": "心斎橋・アメ村 アイドルライブ日程",
        "title": "신사이바시·아메무라 아이돌 공연 일정 · 오늘·주말 라이브하우스 | 오시스테",
        "match": match_shinsaibashi,
        "para2_ko": "아메리카무라 DROP·BEYOND·FANJ twice, 신사이바시 VARON·CLAPPER·SHOVEL·OSAKA MUSE처럼 아메무라·신사이바시 라이브하우스의 공연을 날짜순으로 모았어요. 회장 이름을 누르면 가까운 역·출구·도보 시간을 볼 수 있어요.",
        "para2_ja": "アメリカ村 DROP・BEYOND・FANJ twice、心斎橋 VARON・CLAPPER・SHOVEL・OSAKA MUSE など、アメ村・心斎橋のライブハウス公演を日付順にまとめました。会場名を押すと最寄駅・出口・徒歩時間を確認できます。",
    },
    {
        "file": "umeda-idol.html", "key": "umeda", "kind": "area",
        "priority": "0.8", "changefreq": "daily",
        "area_ko": "우메다", "area_ja": "梅田",
        "nav_ko": "우메다", "nav_ja": "梅田",
        "h1_ko": "우메다 아이돌 공연 일정", "h1_ja": "梅田 アイドルライブ日程",
        "title": "우메다 아이돌 공연 일정 · 오늘·주말 라이브하우스 | 오시스테",
        "match": match_umeda,
        "para2_ko": "우메다 amHALL·BANGBOO·Zeela·BananaHall 등 우메다 라이브하우스의 아이돌 공연과 팝업·오시카츠 일정을 날짜순으로 모았어요. 회장 이름을 누르면 가까운 역·출구·도보 시간을 볼 수 있어요.",
        "para2_ja": "梅田 amHALL・BANGBOO・Zeela・BananaHall など、梅田のライブハウスのアイドル公演とポップアップ・推し活イベントを日付順にまとめました。会場名を押すと最寄駅・出口・徒歩時間を確認できます。",
    },
    {
        "file": "namba-idol.html", "key": "namba", "kind": "area",
        "priority": "0.8", "changefreq": "daily",
        "area_ko": "난바", "area_ja": "難波",
        "nav_ko": "난바", "nav_ja": "難波",
        "h1_ko": "난바 아이돌 공연 일정", "h1_ja": "難波 アイドルライブ日程",
        "title": "난바 아이돌 공연 일정 · 오늘·주말 라이브하우스 | 오시스테",
        "match": match_namba,
        "para2_ko": "난바 Hatch·난바메레(NAMBA Mele)·난바 파크스·난바CITY 등 난바 일대 회장의 아이돌 공연과 팝업·오시카츠 일정을 날짜순으로 모았어요. 회장 이름을 누르면 가까운 역·출구·도보 시간을 볼 수 있어요.",
        "para2_ja": "なんばHatch・難波メレ（NAMBA Mele）・なんばパークス・なんばCITY など、難波エリアの会場のアイドル公演とポップアップ・推し活イベントを日付順にまとめました。会場名を押すと最寄駅・出口・徒歩時間を確認できます。",
    },
    {
        "file": "amemura-beyond.html", "key": "beyond", "kind": "venue",
        "priority": "0.7", "changefreq": "daily",
        "area_ko": "아메리카무라 BEYOND", "area_ja": "アメリカ村 BEYOND",
        "nav_ko": "아메리카무라 BEYOND", "nav_ja": "アメリカ村 BEYOND",
        "h1_ko": "아메리카무라 BEYOND 공연 일정 · 가는 법",
        "h1_ja": "アメリカ村 BEYOND 公演スケジュール・アクセス",
        "title": "아메리카무라 BEYOND 공연 일정 · 가는 법·오늘 라이브 | 오시스테",
        "venue_id": "americamura-beyond",
        "match": match_beyond,
        "para2_ko": "요쓰바시역 5번 출구에서 도보 3분, 신사이바시역 7번 출구에서 도보 6분이에요. 아메리카무라 DROP의 아래층(B2F)에 있어요. 코인락커·입장 팁은 아래 회장 안내에서 확인하세요.",
        "para2_ja": "四ツ橋駅5番出口から徒歩3分、心斎橋駅7番出口から徒歩6分。アメリカ村 DROPの下（B2F）にあります。コインロッカー・入場のヒントは下の会場案内でご確認ください。",
    },
)

TODAY_PAGE = {
    "file": "osaka-today.html", "key": "today", "kind": "today",
    "priority": "0.8", "changefreq": "daily",
    "nav_ko": "오늘·이번 주말", "nav_ja": "今日・週末",
    # 2026-12-30 QA — 390px 日本語 H1 이 「今日の大阪アイドルラ / イブ」 로 잘리던 줄바꿈을 고친다(다른 랜딩과 같은 공백 구분).
    "h1_ko": "오늘의 오사카 아이돌 라이브", "h1_ja": "今日の大阪 アイドルライブ",
    "title": "오늘 오사카 아이돌 라이브 일정 · 이번 주말 공연 | 오시스테",
    "match": is_osaka,
    "para2_ko": "지하아이돌부터 K-POP·일본아이돌·아티스트·오시카츠까지, 오늘과 이번 주말에 오사카에서 열리는 공연을 한 화면에 모았어요. 장르별로 더 보고 싶다면 위 장르 링크를 눌러 주세요.",
    "para2_ja": "地下アイドルからK-POP・日本アイドル・アーティスト・推し活まで、今日と今週末に大阪で開催される公演を1画面にまとめました。ジャンル別に見たいときは上のジャンルリンクを押してください。",
}

# 사이트 내비 순서: 장르(1순위) → 지역(2순위)
LANDING_PAGES = tuple(GENRE_PAGES) + tuple(AREA_PAGES) + (TODAY_PAGE,)
LANDING_FILES = tuple(p["file"] for p in LANDING_PAGES)
LANDING_PAGE_BY_FILE = {p["file"]: p for p in LANDING_PAGES}

# 장르 7칩(사이트 필터와 같은 순서) — 페이지가 있는 장르는 랜딩으로, 나머지는 메인 필터로 연결한다.
GENRE_NAV = (
    {"href": "idol-stay.html?cat=all", "label_ko": "전체", "label_ja": "すべて"},
    {"file": "osaka-kpop.html", "label_ko": "K-POP", "label_ja": "K-POP"},
    {"file": "osaka-jidol.html", "label_ko": "일본아이돌", "label_ja": "日本アイドル"},
    {"file": "osaka-chika-idol.html", "label_ko": "지하아이돌", "label_ja": "地下アイドル"},
    {"file": "osaka-artist.html", "label_ko": "아티스트", "label_ja": "アーティスト"},
    {"href": "idol-stay.html?cat=character", "label_ko": "애니·2.5D", "label_ja": "アニメ・2.5D"},
    {"file": "osaka-oshi.html", "label_ko": "오시카츠", "label_ja": "推し活"},
)
AREA_NAV = (
    {"file": "shinsaibashi-idol.html", "label_ko": "신사이바시·아메무라", "label_ja": "心斎橋・アメ村"},
    {"file": "umeda-idol.html", "label_ko": "우메다", "label_ja": "梅田"},
    {"file": "namba-idol.html", "label_ko": "난바", "label_ja": "難波"},
    {"file": "amemura-beyond.html", "label_ko": "아메리카무라 BEYOND", "label_ja": "アメリカ村 BEYOND"},
    {"file": "osaka-today.html", "label_ko": "오늘·이번 주말", "label_ja": "今日・週末"},
)


# --------------------------------------------------------------------------- 카드·목록 HTML

def _meaningful_tour(ev: dict) -> str:
    tour = str(ev.get("tourKo") or "").strip()
    artist = str(ev.get("artistKo") or "").strip()
    if not tour:
        return ""
    if _COLLECTOR_TOUR_RE.search(tour) or _COLLECTOR_TOUR_RE.search(str(ev.get("tourJa") or "")):
        return ""
    if tour == artist or tour in artist or artist in tour:
        return ""
    return tour


def _tour_ja(ev: dict) -> str:
    tour = str(ev.get("tourJa") or "").strip()
    if not tour or _COLLECTOR_TOUR_RE.search(tour):
        return ""
    artist = str(ev.get("artistJa") or "").strip()
    if tour == artist or tour in artist or artist in tour:
        return ""
    return tour


def _detail_url(ev: dict) -> str:
    url = str(ev.get("detailUrl") or "").strip()
    return url if url.startswith(("https://", "http://")) else ""


# 제3자 일정 집계 사이트(포털) — 공식 링크가 아니므로 JSON-LD 의 url·offers.url·organizer.url 에
# 쓰지 않는다. 공식 링크가 없으면 그 필드를 비운다(2026-12-25 ラジオクレイジー 오정보 수정·
# Eventernote·LiveFans 추가).
AGGREGATOR_HOSTS = ("idol-live.net", "idolgenba.com", "idolwatch.jp", "eventernote.com", "livefans.jp")


def is_aggregator_url(url) -> bool:
    """제3자 일정 집계 사이트 주소인가."""
    u = str(url or "").strip()
    if not u.startswith(("https://", "http://")):
        return False
    host = re.sub(r"^https?://", "", u).split("/", 1)[0].split(":", 1)[0].lower()
    return any(host == h or host.endswith("." + h) for h in AGGREGATOR_HOSTS)


def _official_url(value) -> str:
    """HTTP(S) URL 중 제3자 집계 사이트가 아닌 공식 링크만. 아니면 빈 문자열."""
    u = str(value or "").strip()
    if not u.startswith(("https://", "http://")) or is_aggregator_url(u):
        return ""
    return u


def _map_url(ev: dict) -> str:
    url = str(ev.get("map") or "").strip()
    return url if url.startswith("https://") else ""


def _venue_slug(ev: dict, guide_slug) -> str:
    if not guide_slug:
        return ""
    try:
        return guide_slug(ev.get("venueKo") or "", ev.get("venueJa") or "") or ""
    except Exception:  # noqa: BLE001
        return ""


def render_card(ev: dict, guide_slug) -> str:
    eid = esc(ev.get("id"))
    start = str(ev.get("start") or "")
    end = str(ev.get("end") or start)
    slug = _venue_slug(ev, guide_slug)
    venue_ko = ev.get("venueKo") or ""
    venue_ja = ev.get("venueJa") or ""
    if slug:
        venue_html = '<a class="ev-venue" href="venues.html#%s" %s>%s</a>' % (
            esc(slug), pa(venue_ko, venue_ja), esc(venue_ko))
    else:
        venue_html = '<span class="ev-venue" %s>%s</span>' % (pa(venue_ko, venue_ja), esc(venue_ko))
    tour_ko = _meaningful_tour(ev)
    tour_ja = _tour_ja(ev)
    tour_html = ""
    if tour_ko and tour_ja:
        tour_html = '<p class="ev-tour" %s>%s</p>' % (pa(tour_ko, tour_ja), esc(tour_ko))
    links = []
    detail = _detail_url(ev)
    if detail:
        links.append('<a class="ev-link" href="%s" target="_blank" rel="noopener" %s>공식 정보 ↗</a>' % (
            esc(detail), pa("공식 정보 ↗", "公式情報 ↗")))
    mp = _map_url(ev)
    if mp:
        links.append('<a class="ev-link map" href="%s" target="_blank" rel="noopener" %s>📍 지도</a>' % (
            esc(mp), pa("📍 지도", "🗺️ Googleマップ")))
    links_html = ('<div class="ev-links">%s</div>' % "".join(links)) if links else ""
    artist_ko_html = protect_title_html(ev.get("artistKo") or "")
    artist_ja_html = protect_title_html(ev.get("artistJa") or "")
    artist_html_attrs = ' data-ko-html="%s" data-ja-html="%s"' % (esc(artist_ko_html), esc(artist_ja_html))
    return (
        '<article class="ev-card" data-event="%s" data-date="%s">'
        '<div class="ev-head">'
        '<span class="ev-cat" %s>%s</span>'
        '<span class="ev-date" %s>%s</span>'
        '</div>'
        '<p class="ev-artist" %s%s>%s</p>'
        '%s'
        '<div class="ev-meta">%s<span class="ev-time" %s>%s</span></div>'
        '%s'
        '</article>'
    ) % (
        eid, esc(start),
        pa(ev.get("catKo") or "", ev.get("catJa") or ""), esc(ev.get("catKo") or ""),
        pa(range_ko(start, end), range_ja(start, end)), esc(range_ko(start, end)),
        pa(protect_title(ev.get("artistKo") or ""), protect_title(ev.get("artistJa") or "")), artist_html_attrs,
        artist_ko_html,
        tour_html,
        venue_html,
        pa(ev.get("timeKo") or "", ev.get("timeJa") or ""), esc(ev.get("timeKo") or ""),
        links_html,
    )


def render_mini(ev: dict) -> str:
    start = str(ev.get("start") or "")
    return (
        '<li class="mini-row" data-event="%s">'
        '<span class="mini-date" %s>%s</span>'
        '<strong class="mini-artist" %s>%s</strong>'
        '<span class="mini-venue" %s>%s</span>'
        '</li>'
    ) % (
        esc(ev.get("id")),
        pa(short_date_ko(start), short_date_ja(start)), esc(short_date_ko(start)),
        pa(ev.get("artistKo") or "", ev.get("artistJa") or ""), esc(ev.get("artistKo") or ""),
        pa(ev.get("venueKo") or "", ev.get("venueJa") or ""), esc(ev.get("venueKo") or ""),
    )


# --------------------------------------------------------------------------- JSON-LD

def _jsonld_script(doc) -> str:
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return '<script type="application/ld+json">' + text + "</script>"


def _event_name(ev: dict) -> str:
    artist = str(ev.get("artistKo") or "").strip()
    tour = _meaningful_tour(ev)
    if not artist:
        return tour
    if tour and tour != artist and tour not in artist and artist not in tour:
        return artist + " — " + tour
    return artist


# 이벤트 regionKo → 도도부현(한국어). 데이터에 도도부현 칸이 없어 확인되는 사실 범위에서만 적는다.
_JSONLD_PREF_BY_REGION_KO = {
    "오사카": "오사카부", "아메무라": "오사카부", "우메다": "오사카부", "신사이바시": "오사카부",
    "기타호리에": "오사카부", "난바": "오사카부", "덴노지·아베노": "오사카부",
    "도쿄": "도쿄도", "치바": "치바현", "후쿠오카": "후쿠오카현", "삿포로": "홋카이도",
    "나고야": "아이치현", "요코하마": "가나가와현", "고베": "효고현", "교토": "교토부",
    "사이타마": "사이타마현",
}


def _postal_address_from_ko(addr_ko: str) -> dict:
    """'542-0086 오사카부 오사카시 …' 같은 회장 가이드의 실제 주소(한국어) → PostalAddress."""
    addr = str(addr_ko or "").strip()
    pa = {"@type": "PostalAddress", "addressCountry": "JP"}
    if not addr:
        return pa
    postal, street = "", addr
    m = re.match(r"^〒?(\d{3}-\d{4})\s+(.+)$", addr)
    if m:
        postal, street = m.group(1), m.group(2)
    if postal:
        pa["postalCode"] = postal
    region = street.split()[0] if street else ""
    if region.endswith(("도", "부", "현")) and len(region) <= 6:
        pa["addressRegion"] = region
    if street:
        pa["streetAddress"] = street
    return pa


def _jsonld_address_maps(venue_guides_doc):
    """회장 가이드(실제 주소) → ({slug: guide}, {이름: guide})."""
    by_slug, by_name = {}, {}
    for v in (venue_guides_doc or {}).get("venues") or []:
        if not isinstance(v, dict):
            continue
        if v.get("id"):
            by_slug[str(v["id"])] = v
        for key in (v.get("nameKo"), v.get("nameJa"), v.get("aliasKo"), v.get("aliasJa")):
            if key:
                by_name.setdefault(str(key), v)
    return by_slug, by_name


def _jsonld_location_address(ev: dict, by_slug: dict, by_name: dict, guide_slug) -> dict:
    """이벤트 회장 → PostalAddress. 회장 가이드에 실제 주소가 있으면 그 주소를 쓰고,
    없으면 데이터로 확인되는 도도부현·국가만 적는다(주소를 지어내지 않는다)."""
    slug = _venue_slug(ev, guide_slug)
    guide = by_slug.get(slug) if slug else None
    if guide is None:
        guide = by_name.get(str(ev.get("venueKo") or "").strip()) or by_name.get(str(ev.get("venueJa") or "").strip())
    if guide and guide.get("addressKo"):
        return _postal_address_from_ko(guide["addressKo"])
    pa = {"@type": "PostalAddress", "addressCountry": "JP"}
    pref = _JSONLD_PREF_BY_REGION_KO.get(str(ev.get("regionKo") or "").strip())
    if pref:
        pa["addressRegion"] = pref
    return pa


def _jsonld_date_ko(iso: str):
    try:
        return datetime.date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return None


def _jsonld_date_range_ko(start: str, end: str) -> str:
    s = _jsonld_date_ko(start)
    e = _jsonld_date_ko(end or start)
    if not s:
        return ""
    if not e or e == s:
        return "%d년 %d월 %d일" % (s.year, s.month, s.day)
    if s.year == e.year and s.month == e.month:
        return "%d년 %d월 %d일~%d일" % (s.year, s.month, s.day, e.day)
    if s.year == e.year:
        return "%d년 %d월 %d일~%d월 %d일" % (s.year, s.month, s.day, e.month, e.day)
    return "%d년 %d월 %d일~%d년 %d월 %d일" % (s.year, s.month, s.day, e.year, e.month, e.day)


def _jsonld_description(ev: dict) -> str:
    """실제 공개 데이터(공연명·날짜·회장·지역·장르)만으로 만든 짧은 한국어 설명."""
    name = _event_name(ev)
    venue = str(ev.get("venueKo") or "").strip()
    dates = _jsonld_date_range_ko(ev.get("start"), ev.get("end"))
    if name and dates and venue:
        text = "%s 공연이 %s에 %s에서 열립니다." % (name, dates, venue)
    elif name and dates:
        text = "%s 공연이 %s에 열립니다." % (name, dates)
    elif name and venue:
        text = "%s 공연이 %s에서 열립니다." % (name, venue)
    elif name:
        text = "%s 공연입니다." % name
    else:
        text = ""
    label = " ".join(x for x in (str(ev.get("regionKo") or "").strip(), str(ev.get("catKo") or "").strip()) if x)
    if label:
        text += " %s 공연 일정입니다." % label
    return text.strip()


def _jsonld_offers(ev: dict):
    """실제 예매/이벤트 링크·가격 데이터가 있을 때만 Offer 를 만든다(가격을 지어내지 않는다).

    url: 공식 예매 링크(ticketUrl) → 공식 이벤트 페이지(detailUrl). 제3자 집계 사이트 주소는 쓰지 않는다.
    price: 데이터에서 읽어낸 최저 엔화 가격(priceJpy)이 있을 때만 넣는다.
    availability: 데이터에 매진 표기(soldOut)가 있으면 SoldOut, 입고 확인(ticketInStock)이
    명시된 경우에만 InStock. 확인되지 않으면 넣지 않는다.
    validFrom: 데이터에 실제 판매 개시일(validFrom — ticketSaleStart 에서 온 값)이 있을 때만 넣는다.
    사이트 동기화 기준일을 판매 개시일로 지어 넣지 않는다.
    """
    url = _official_url(ev.get("ticketUrl")) or _official_url(_detail_url(ev))
    price = ev.get("priceJpy")
    if isinstance(price, bool) or not isinstance(price, int):
        price = None
    if not url and price is None:
        return None
    offer = {"@type": "Offer"}
    if url:
        offer["url"] = url
    if price is not None:
        offer["price"] = price
        offer["priceCurrency"] = "JPY"
    if ev.get("soldOut"):
        offer["availability"] = "https://schema.org/SoldOut"
    elif ev.get("ticketInStock") is True:
        offer["availability"] = "https://schema.org/InStock"
    valid_from = str(ev.get("validFrom") or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", valid_from):
        offer["validFrom"] = valid_from
    return offer


def build_music_event(ev: dict, address: dict = None) -> dict:
    start = str(ev.get("start") or "").strip()
    end = str(ev.get("end") or start).strip() or start
    # 종료 시각은 데이터에 직접 적힌 경우(t1Verified)에만 시각까지. 기본 2시간 가정을 지어 넣지 않는다.
    end_clock = str(ev.get("t1") or "") if ev.get("t1Verified") else ""
    node = {
        "@type": "MusicEvent",
        "name": _event_name(ev),
        "startDate": iso_clock(start, ev.get("t0") or ""),
        "endDate": iso_clock(end, end_clock),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
    }
    venue = str(ev.get("venueKo") or "").strip()
    if venue:
        loc = {"@type": "MusicVenue", "name": venue}
        mp = _map_url(ev)
        if mp:
            loc["url"] = mp
        loc["address"] = address or {"@type": "PostalAddress", "addressCountry": "JP"}
        node["location"] = loc
    artist = str(ev.get("artistKo") or "").strip()
    if artist:
        node["performer"] = {"@type": "MusicGroup", "name": artist}
    detail = _official_url(_detail_url(ev))
    if detail:
        node["url"] = detail
    node["image"] = OG_IMAGE
    desc = _jsonld_description(ev)
    if desc:
        node["description"] = desc
    offers = _jsonld_offers(ev)
    if offers:
        node["offers"] = offers
    org_name = str(ev.get("organizerName") or artist).strip()
    if org_name:
        org = {"@type": "Organization", "name": org_name}
        org_url = _official_url(ev.get("organizerUrl"))
        if org_url:
            org["url"] = org_url
        node["organizer"] = org
    return node


def build_jsonld(page: dict, title: str, desc: str, listed: list,
                 venue_guides_doc=None, guide_slug=None) -> str:
    page_url = BASE_URL + page["file"]
    website = {
        "@type": "WebSite",
        "@id": WEBSITE_ID,
        "name": "오시스테 (Oshiste)",
        "alternateName": ["오시스테", "推しステ", "Oshiste"],
        "url": BASE_URL + "idol-stay.html",
        "inLanguage": ["ko", "ja"],
        "description": SITE_DESC,
    }
    webpage = {
        "@type": "CollectionPage",
        "@id": page_url + "#webpage",
        "url": page_url,
        "name": title,
        "description": desc,
        # KO 기본 + JA(?lang=ja) 토글 페이지 — T-375: WebSite 와 같은 이중 언어 표기
        "inLanguage": ["ko", "ja"],
        "isPartOf": {"@id": WEBSITE_ID},
        "breadcrumb": {"@id": page_url + "#breadcrumb"},
        "mainEntity": {"@id": page_url + "#events"},
    }
    crumb = {
        "@type": "BreadcrumbList",
        "@id": page_url + "#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "오시스테", "item": BASE_URL + "idol-stay.html"},
            {"@type": "ListItem", "position": 2, "name": page["h1_ko"], "item": page_url},
        ],
    }
    elements = []
    by_slug, by_name = _jsonld_address_maps(venue_guides_doc)
    for i, ev in enumerate(listed, 1):
        address = _jsonld_location_address(ev, by_slug, by_name, guide_slug)
        node = build_music_event(ev, address=address)
        node["@id"] = page_url + "#event-" + str(ev.get("id") or i)
        elements.append({"@type": "ListItem", "position": i, "item": node})
    item_list = {
        "@type": "ItemList",
        "@id": page_url + "#events",
        "name": page["h1_ko"],
        "numberOfItems": len(elements),
        "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "itemListElement": elements,
    }
    return _jsonld_script({"@context": "https://schema.org", "@graph": [website, webpage, crumb, item_list]})


# --------------------------------------------------------------------------- 공통 조각

def _nav_html(current_file: str, suffix: str = "") -> str:
    """장르(1순위) → 지역(2순위) 그룹 내비. suffix 로 상단/하단 id 가 겹치지 않게 한다."""
    def chips(items, cls):
        out = []
        for it in items:
            href = it.get("href") or it["file"]
            active = it.get("file") == current_file
            attrs = pa(it["label_ko"], it["label_ja"])
            cur = ' aria-current="page"' if active else ""
            klass = cls + (" active" if active else "")
            out.append('<a class="%s" href="%s" %s%s>%s</a>' % (
                klass, esc(href), attrs, cur, esc(it["label_ko"])))
        return "".join(out)

    nav_cls = "landing-nav bottom" if suffix else "landing-nav"
    return (
        '<nav class="%s" data-aria-ko="장르별·지역별 공연 페이지" '
        'data-aria-ja="ジャンル別・エリア別公演ページ" aria-label="장르별·지역별 공연 페이지">'
        '<div class="nav-row" id="nav-genre%s">'
        '<span class="nav-lbl" %s>장르</span>'
        '<div class="filter-strip">%s</div>'
        '</div>'
        '<div class="nav-row" id="nav-area%s">'
        '<span class="nav-lbl" %s>지역</span>'
        '<div class="filter-strip">%s</div>'
        '</div>'
        '</nav>'
    ) % (
        nav_cls, suffix,
        pa("장르", "ジャンル"), chips(GENRE_NAV, "chip"),
        suffix,
        pa("지역", "エリア"), chips(AREA_NAV, "chip soft"),
    )


FOOTER_LINKS = (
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
        for href, ko, ja in FOOTER_LINKS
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


def _head_html(page: dict, title: str, desc: str, jsonld_script: str) -> str:
    page_url = BASE_URL + esc(page["file"])
    # 2026-12-28 GSC 중복 canonical 정리(T-395): ‑ja 스텁은 색인 대상이 아니라 도착 KO 페이지로 canonical 을 모은다.
    # 그래서 KO 쪽 hreflang ja(스텁 지목)는 두지 않고, 모든 KO 랜딩이 자기 자신을 가리키는
    # hreflang ko · x-default 두 줄을 가진다(sitemap.xml 의 xhtml:link 와 같은 값 — 2027-01-03 SEO 정비).
    # 실본문 일본어 페이지(P0-3)가 생기면 그때 ja 를 다시 연결한다.
    hreflang = (
        '  <link rel="alternate" hreflang="ko" href="%s%s">\n'
        '  <link rel="alternate" hreflang="x-default" href="%s%s">\n'
    ) % (BASE_URL, page["file"], BASE_URL, page["file"])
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
        '  <link rel="stylesheet" href="assets/home-btn.css?v=20261228a">\n'
        '  <!-- OSHISTE_LANDING_JSONLD_START:%s -->\n'
        '  %s\n'
        '  <!-- OSHISTE_LANDING_JSONLD_END:%s -->\n'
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
        '</head>\n'
    ) % (
        esc(title), esc(title), esc(desc), OG_IMAGE, OG_ALT, esc(desc), page_url, hreflang, page_url,
        SITE_NAME, OG_IMAGE, OG_ALT, esc(title), esc(desc), AUTHOR,
        page["key"], jsonld_script, page["key"], GSC_TOKEN, GA_ID, GA_ID,
    )


def _venue_info_html(guide: dict) -> str:
    """회장 가이드(venue_guides.json) 1곳 → venues.html 카드와 같은 결의 안내."""
    if not guide:
        return ""
    name_ko = guide.get("nameKo") or ""
    name_ja = guide.get("nameJa") or ""
    head = (
        '<div class="venue-head">'
        '<h3 class="venue-name" %s>%s</h3>'
        '<p class="venue-address" %s>%s</p>'
        '</div>'
    ) % (
        pa(name_ko, name_ja), esc(name_ko),
        pa(guide.get("addressKo") or "", guide.get("addressJa") or ""), esc(guide.get("addressKo") or ""),
    )
    body = []
    if guide.get("accessSummaryKo"):
        body.append(
            '<div><p class="sec-lbl" %s>🚉 가까운 역·출구·도보</p>'
            '<p class="venue-text" %s>%s</p></div>'
            % (pa("🚉 가까운 역·출구·도보", "🚉 最寄駅・出口・徒歩"),
               pa(guide.get("accessSummaryKo") or "", guide.get("accessSummaryJa") or ""),
               esc(guide.get("accessSummaryKo") or "")))
    stations = guide.get("stations") or []
    if stations:
        rows = []
        for st in stations:
            rows.append(
                '<li class="station-row">'
                '<span class="station-line" %s>%s</span>'
                '<span class="station-name" %s>%s</span>'
                '<span class="station-exit" %s>%s</span>'
                '<span class="station-walk" %s>%s</span>'
                '</li>'
                % (
                    pa(st.get("lineKo") or "", st.get("lineJa") or ""), esc(st.get("lineKo") or ""),
                    pa(st.get("stationKo") or "", st.get("stationJa") or ""), esc(st.get("stationKo") or ""),
                    pa(st.get("exitKo") or "", st.get("exitJa") or ""), esc(st.get("exitKo") or ""),
                    pa(st.get("walkKo") or "", st.get("walkJa") or ""), esc(st.get("walkKo") or ""),
                ))
        body.append('<ul class="station-list">%s</ul>' % "".join(rows))
    lockers = guide.get("lockers") or {}
    if lockers.get("summaryKo"):
        items = "".join(
            '<li %s>%s</li>' % (pa(it.get("ko") or "", it.get("ja") or ""), esc(it.get("ko") or ""))
            for it in (lockers.get("items") or [])
        )
        klass = "locker-box has-locker" if lockers.get("available") else "locker-box"
        body.append(
            '<div><p class="sec-lbl mint" %s>🎒 코인락커·짐 보관</p>'
            '<div class="%s"><p class="locker-summary" %s>%s</p>'
            '<ul class="bullet-list">%s</ul></div></div>'
            % (pa("🎒 코인락커·짐 보관", "🎒 コインロッカー・荷物預かり"), klass,
               pa(lockers.get("summaryKo") or "", lockers.get("summaryJa") or ""),
               esc(lockers.get("summaryKo") or ""), items))
    tips = guide.get("tips") or {}
    if tips.get("entryKo") or tips.get("exitKo"):
        boxes = []
        for title_ko, title_ja, kk, jk in (("입장", "入場", "entryKo", "entryJa"), ("퇴장", "退場", "exitKo", "exitJa")):
            if tips.get(kk):
                li = "".join(
                    '<li %s>%s</li>' % (pa(t, t2), esc(t))
                    for t, t2 in zip(tips.get(kk) or [], tips.get(jk) or []))
                boxes.append('<div class="tip-box"><h4 %s>%s</h4><ul class="bullet-list">%s</ul></div>'
                             % (pa(title_ko, title_ja), esc(title_ko), li))
        body.append('<div><p class="sec-lbl" %s>🎟️ 입장·퇴장 팁</p><div class="tips-grid">%s</div></div>'
                    % (pa("🎟️ 입장·퇴장 팁", "🎟️ 入退場のヒント"), "".join(boxes)))
    links = []
    if guide.get("officialUrl"):
        links.append('<a class="venue-link" href="%s" target="_blank" rel="noopener" %s>공식 사이트 ↗</a>'
                     % (esc(guide["officialUrl"]), pa("공식 사이트 ↗", "公式サイト ↗")))
    if guide.get("accessUrl"):
        links.append('<a class="venue-link" href="%s" target="_blank" rel="noopener" %s>공식 액세스 페이지 ↗</a>'
                     % (esc(guide["accessUrl"]), pa("공식 액세스 페이지 ↗", "公式アクセスページ ↗")))
    links.append('<a class="venue-link" href="venues.html#%s" %s>회장 가이드에서 보기</a>'
                 % (esc(guide.get("id") or ""), pa("회장 가이드에서 보기", "会場ガイドで見る")))
    links.append('<a class="venue-link map" href="https://www.google.com/maps/search/?api=1&query=%s" target="_blank" rel="noopener" %s>📍 지도</a>'
                 % (esc(guide.get("addressJa") or guide.get("nameJa") or "").replace(" ", "%20"),
                    pa("📍 지도", "🗺️ Googleマップ")))
    body.append('<div class="venue-links">%s</div>' % "".join(links))
    return '<div class="venue-card">%s<div class="venue-body">%s</div></div>' % (
        head, "".join(body))


# --------------------------------------------------------------------------- 페이지 렌더

def _weekend_days(today: datetime.date):
    """가장 가까운 토·일 (오늘이 토·일이면 오늘부터)."""
    offset = (5 - today.weekday()) % 7
    sat = today + datetime.timedelta(days=offset)
    return sat, sat + datetime.timedelta(days=1)


def _overlaps(ev: dict, day: datetime.date) -> bool:
    s = _date(ev.get("start"))
    e = _date(ev.get("end") or ev.get("start"))
    if not s or not e:
        return False
    # 자정 넘김 공연(예: 12/31 22:00~27:30)은 실제 종료일(1/1)까지 오늘 일정에 포함한다.
    eff = oshiste_event_end.effective_end_date(ev) or e
    return s <= day <= eff


def _sort_key(ev: dict):
    return (str(ev.get("start") or ""), str(ev.get("t0") or "99:99"), str(ev.get("id") or ""))


def _stats(events: list, today: datetime.date) -> dict:
    sat, sun = _weekend_days(today)
    today_evs = [e for e in events if _overlaps(e, today)]
    weekend_evs = [e for e in events if _overlaps(e, sat) or _overlaps(e, sun)]
    venues = {}
    for e in events:
        name = e.get("venueKo") or ""
        venues[name] = venues.get(name, 0) + 1
    return {
        "total": len(events),
        "today": len(today_evs),
        "weekend": len(weekend_evs),
        "venues": len(venues),
        "top_venues": sorted(venues.items(), key=lambda kv: (-kv[1], kv[0]))[:8],
        "sat": sat, "sun": sun,
    }


def _empty_note(ko: str, ja: str) -> str:
    return '<p class="empty-note" %s>%s</p>' % (pa(ko, ja), esc(ko))


def _mini_section(sec_id: str, title_ko: str, title_ja: str, events: list, empty_ko: str, empty_ja: str) -> str:
    head = (
        '<div class="sec-head">'
        '<h2 class="sec-title" id="h-%s" %s>%s</h2>'
        '<span class="sec-count" %s>%s</span>'
        '</div>'
    ) % (
        sec_id, pa(title_ko, title_ja), esc(title_ko),
        pa("%d건" % len(events), "%d件" % len(events)), esc("%d건" % len(events)),
    )
    if events:
        body = '<ul class="mini-list">%s</ul>' % "".join(render_mini(e) for e in events)
    else:
        body = _empty_note(empty_ko, empty_ja)
    return '<section class="day-sec" id="%s" aria-labelledby="h-%s">%s%s</section>' % (sec_id, sec_id, head, body)


def _upcoming_html(events: list, today: datetime.date, title_ko: str, title_ja: str, guide_slug) -> str:
    today_iso = today.isoformat()
    def _eff_end_iso(ev):
        d = oshiste_event_end.effective_end_date(ev)
        return d.isoformat() if d else str(ev.get("end") or ev.get("start") or "")

    ongoing = [e for e in events
               if str(e.get("start") or "") < today_iso <= _eff_end_iso(e)]
    starting = [e for e in events if str(e.get("start") or "") >= today_iso]
    head = (
        '<div class="sec-head">'
        '<h2 class="sec-title" id="h-upcoming" %s>%s</h2>'
        '<span class="sec-count" %s>%s</span>'
        '</div>'
        '<p class="sec-sub" %s>날짜가 가까운 공연부터 순서대로 보여줘요. 회장 이름을 누르면 회장 가이드로 이동해요.</p>'
    ) % (
        pa(title_ko, title_ja), esc(title_ko),
        pa("%d건" % len(events), "%d件" % len(events)), esc("%d건" % len(events)),
        pa("날짜가 가까운 공연부터 순서대로 보여줘요. 회장 이름을 누르면 회장 가이드로 이동해요.",
           "日付が近い公演から順に表示します。会場名を押すと会場ガイドに移動します。"),
    )
    chunks = []
    if ongoing:
        rows = "".join(render_card(e, guide_slug) for e in sorted(ongoing, key=_sort_key))
        chunks.append(
            '<h3 class="day-head"><span %s>%s</span><span class="day-cnt" %s>%s</span></h3><div class="ev-list">%s</div>'
            % (pa("진행 중 · " + short_date_ko(today_iso), "開催中・" + short_date_ja(today_iso)),
               esc("진행 중 · " + short_date_ko(today_iso)),
               pa("%d건" % len(ongoing), "%d件" % len(ongoing)), esc("%d건" % len(ongoing)), rows))
    by_day = {}
    for e in sorted(starting, key=_sort_key):
        by_day.setdefault(str(e.get("start") or "")[:10], []).append(e)
    for day_iso in sorted(by_day):
        evs = by_day[day_iso]
        rows = "".join(render_card(e, guide_slug) for e in evs)
        chunks.append(
            '<h3 class="day-head"><span %s>%s</span><span class="day-cnt" %s>%s</span></h3><div class="ev-list">%s</div>'
            % (pa(short_date_ko(day_iso), short_date_ja(day_iso)), esc(short_date_ko(day_iso)),
               pa("%d건" % len(evs), "%d件" % len(evs)), esc("%d건" % len(evs)), rows))
    return '<section class="day-sec" id="upcoming" aria-labelledby="h-upcoming">%s%s</section>' % (head, "".join(chunks))


def _venue_chips_html(top_venues: list, guides_by_name: dict, title_ko: str, title_ja: str,
                     venue_ja_by_ko=None) -> str:
    """회장 요약 칩. 회장 이름도 data-ko/data-ja 쌍으로 언어 전환한다(JA 칸 한글 0건)."""
    ja_map = venue_ja_by_ko or {}
    items = []
    for name, cnt in top_venues:
        if not name:
            continue
        guide = guides_by_name.get(name)
        slug = (guide or {}).get("id") or ""
        name_ja = str(ja_map.get(name) or "").strip() or "会場"
        attrs = pa(name, name_ja)
        if slug:
            name_html = '<a href="venues.html#%s" %s>%s</a>' % (esc(slug), attrs, esc(name))
        else:
            name_html = '<span %s>%s</span>' % (attrs, esc(name))
        items.append(
            '<li class="venue-chip">%s<span class="venue-cnt" %s>%s</span></li>'
            % (name_html, pa("%d건" % cnt, "%d件" % cnt), esc("%d건" % cnt))
        )
    return (
        '<section class="day-sec" id="venues" aria-labelledby="h-venues">'
        '<div class="sec-head"><h2 class="sec-title" id="h-venues" %s>%s</h2></div>'
        '<ul class="venue-chips">%s</ul>'
        '</section>'
    ) % (pa(title_ko, title_ja), esc(title_ko), "".join(items))


def _related_html(current_file: str) -> str:
    """하단 관련 링크 — 장르/지역 라벨 그룹 내비 하나만 둔다(같은 링크를 두 번 나열하지 않는다).

    예전에는 일반 칩 목록(related-chips)과 라벨 그룹 내비가 바로 이어서 중복으로 보였다.
    라벨 그룹 내비에는 모든 장르 칩(すべて · アニメ・2.5D 포함)과 모든 지역 칩(アメリカ村 BEYOND · 今日・週末 포함)이 있다.
    """
    return (
        '<section class="day-sec" id="related" aria-labelledby="h-related">'
        '<div class="sec-head"><h2 class="sec-title" id="h-related" %s>다른 장르·지역 공연 보기</h2></div>'
        '%s'
        '</section>'
    ) % (
        pa("다른 장르·지역 공연 보기", "他のジャンル・エリアの公演を見る"),
        _nav_html(current_file, suffix="-bottom"),
    )


def _stat_row(stats: dict, total_label_ko: str, total_label_ja: str) -> str:
    # aria-label 은 applyLang 이 data-aria-ko / data-aria-ja 로 바꾼다.
    cards = (
        (total_label_ko, total_label_ja, stats["total"]),
        ("오늘", "今日", stats["today"]),
        ("이번 주말", "今週末", stats["weekend"]),
        ("회장", "会場", stats["venues"]),
    )
    out = []
    for k_ko, k_ja, val in cards:
        out.append(
            '<div class="stat-card"><span class="stat-k" %s>%s</span>'
            '<span class="stat-v">%d</span><span class="stat-u" %s>%s</span></div>'
            % (pa(k_ko, k_ja), esc(k_ko), val, pa("건", "件"), esc("건")))
    return ('<section class="stat-row" data-aria-ko="규모" data-aria-ja="規模" aria-label="규모">%s</section>'
            % "".join(out))


def _guide_by_name(venue_guides_doc) -> dict:
    out = {}
    for v in (venue_guides_doc or {}).get("venues") or []:
        for key in (v.get("nameKo"), v.get("nameJa")):
            if key:
                out.setdefault(key, v)
    return out


def _dedupe_top_venues(top_venues: list, guide_slug) -> list:
    """같은 회장의 다른 표기(예: Zepp Namba (OSAKA) · Zepp 난바 (OSAKA))를 회장 가이드 slug 로 묶는다."""
    out, index = [], {}
    for name, cnt in top_venues or []:
        if not name:
            continue
        slug = ""
        if guide_slug:
            try:
                slug = guide_slug(name) or ""
            except Exception:  # noqa: BLE001
                slug = ""
        key = ("slug:" + slug) if slug else ("name:" + name)
        if key in index:
            out[index[key]][1] += cnt
        else:
            index[key] = len(out)
            out.append([name, cnt])
    return sorted([(n, c) for n, c in out], key=lambda kv: (-kv[1], kv[0]))


def _venue_ja_map(events: list, guides_by_name: dict) -> dict:
    """venueKo → venueJa. 이벤트의 venueJa 를 먼저 쓰고, 없으면 회장 가이드 이름을 쓴다(JA 칸 한글 금지)."""
    out = {}
    for ev in events or []:
        ko = str(ev.get("venueKo") or "")
        ja = str(ev.get("venueJa") or "")
        if ko and ja and not HANGUL_RE.search(ja):
            out.setdefault(ko, ja)
    for ko, guide in (guides_by_name or {}).items():
        ja = str(guide.get("nameJa") or "")
        if ko and ja and not HANGUL_RE.search(ja):
            out.setdefault(ko, ja)
    return out


def render_page(page: dict, events: list, today: datetime.date, venue_guides_doc=None, guide_slug=None) -> str:
    """페이지 1장 HTML. events 는 이미 오사카·미래 필터된 정렬 목록."""
    events = sorted(events, key=_sort_key)
    stats = _stats(events, today)
    stats["top_venues"] = _dedupe_top_venues(stats["top_venues"], guide_slug)[:8]
    kind = page["kind"]
    today_iso = today.isoformat()
    sat_iso = stats["sat"].isoformat()
    sun_iso = stats["sun"].isoformat()
    today_evs = [e for e in events if _overlaps(e, today)]
    weekend_evs = [e for e in events
                   if (_overlaps(e, stats["sat"]) or _overlaps(e, stats["sun"])) and not _overlaps(e, today)]
    tomorrow = today + datetime.timedelta(days=1)
    tomorrow_evs = [e for e in events if _overlaps(e, tomorrow)]
    guides_by_name = _guide_by_name(venue_guides_doc)
    venue_ja_by_ko = _venue_ja_map(events, guides_by_name)

    # ---------- 제목·설명 (KO 메타는 일본어 0건)
    if kind == "genre":
        title = page["title"]
        # 2027-01-03 SEO: 검색어(오사카 지하아이돌 · 오늘·주말 라이브 · 라이브하우스)를 자연스럽게 앞에 둔다.
        genre_desc = {
            "chika": "오사카 지하아이돌 공연 %d건을 날짜순으로 모았어요. 오늘·이번 주말 라이브하우스 일정과 회장·시작 시각·티켓 정보까지 한눈에 확인하세요.",
            "kpop": "오사카 K-POP 공연 %d건을 날짜순으로 모았어요. 오늘·이번 주말 콘서트·라이브 일정과 회장·시작 시각·티켓 정보까지 한눈에 확인하세요.",
            "jidol": "오사카 일본 아이돌 공연 %d건을 날짜순으로 모았어요. 오늘·이번 주말 돔·아레나 라이브 일정과 회장·시작 시각·티켓 정보까지 한눈에 확인하세요.",
            "artist": "오사카 아티스트 공연·페스티벌 %d건을 날짜순으로 모았어요. 오늘·이번 주말 라이브 일정과 회장·시작 시각·티켓 정보까지 한눈에 확인하세요.",
            "oshi": "오사카에서 열리는 오시카츠 일정 %d건을 날짜순으로 모았어요. 팝업스토어·전시·성지순례 장소와 오늘·이번 주말 일정을 한눈에 확인하세요.",
        }
        desc = genre_desc.get(page["key"]) % stats["total"]
        desc_ja = "大阪で開催される%sのライブスケジュール%d件を日付順にまとめました。今日・今週末の公演と会場情報まで一目で確認できます。" % (
            page["label_ja"] if page["key"] != "oshi" else "推し活イベント", stats["total"])
        hero_sub_ko = "오사카 %s 공연 %d건 (오늘 %d건 · 이번 주말 %d건) · %s 기준" % (
            page["label_ko"], stats["total"], stats["today"], stats["weekend"], fmt_date_ko(today_iso))
        hero_sub_ja = "大阪の%s公演%d件（今日%d件・今週末%d件）・%s時点" % (
            page["label_ja"], stats["total"], stats["today"], stats["weekend"], fmt_date_ja(today_iso))
        top_ko = ", ".join(n for n, _ in stats["top_venues"][:4] if n)
        top_ja = ", ".join(venue_ja_by_ko.get(n, "") for n, _ in stats["top_venues"][:4] if venue_ja_by_ko.get(n))
        para1_ko = "오사카에서 열리는 %s 공연 %d건을 날짜순으로 정리했어요. %s 등 오사카 회장에서 열리는 일정을 확인할 수 있어요." % (
            page["label_ko"], stats["total"], top_ko or "오사카 회장")
        para1_ja = "大阪で開催される%sの公演%d件を日付順にまとめました。%s など大阪の会場で行われる日程を確認できます。" % (
            page["label_ja"], stats["total"], top_ja or "大阪の会場")
        upcoming_ko = "다가오는 %s 공연 일정" % page["label_ko"]
        upcoming_ja = "これからの%s公演日程" % page["label_ja"]
        venue_sec_ko = "%s 공연 회장" % page["label_ko"]
        venue_sec_ja = "%sの会場" % page["label_ja"]
        doc_title_ja = "%s・今日の公演 | 推しステ" % page["h1_ja"]
    elif kind == "area":
        title = page["title"]
        desc = ("%s 일대 라이브하우스·회장에서 열리는 아이돌 공연 %d건을 날짜순으로 모았어요. "
                "오늘·이번 주말 라이브 일정과 회장·가는 법, 시작 시각을 한눈에 확인하세요." % (page["area_ko"], stats["total"]))
        desc_ja = ("%sエリアのライブハウス・会場で行われるアイドル公演%d件を日付順にまとめました。"
                   "今日・今週末の日程と会場・アクセスを一目で確認できます。" % (page["area_ja"], stats["total"]))
        hero_sub_ko = "%s 아이돌 공연 %d건 (오늘 %d건 · 이번 주말 %d건) · %s 기준" % (
            page["area_ko"], stats["total"], stats["today"], stats["weekend"], fmt_date_ko(today_iso))
        hero_sub_ja = "%sのアイドル公演%d件（今日%d件・今週末%d件）・%s時点" % (
            page["area_ja"], stats["total"], stats["today"], stats["weekend"], fmt_date_ja(today_iso))
        top_ko = ", ".join(n for n, _ in stats["top_venues"][:4] if n)
        top_ja = ", ".join(venue_ja_by_ko.get(n, "") for n, _ in stats["top_venues"][:4] if venue_ja_by_ko.get(n))
        para1_ko = "%s 일대에서 열리는 아이돌 공연 %d건을 날짜순으로 정리했어요. %s 등 이 지역 회장의 일정을 확인할 수 있어요." % (
            page["area_ko"], stats["total"], top_ko or "오사카 회장")
        para1_ja = "%sエリアで開催されるアイドル公演%d件を日付順にまとめました。%s などこのエリアの会場の日程を確認できます。" % (
            page["area_ja"], stats["total"], top_ja or "大阪の会場")
        upcoming_ko = "다가오는 %s 공연 일정" % page["area_ko"]
        upcoming_ja = "これからの%s公演日程" % page["area_ja"]
        venue_sec_ko = "%s 공연 회장" % page["area_ko"]
        venue_sec_ja = "%sの会場" % page["area_ja"]
        doc_title_ja = "%s・今日の公演 | 推しステ" % page["h1_ja"]
    elif kind == "venue":
        title = page["title"]
        desc = ("아메리카무라 BEYOND에서 열리는 아이돌 공연 %d건을 날짜순으로 모았어요. "
                "요쓰바시역·신사이바시역에서 가는 길, 오늘·주말 라이브 일정, 코인락커·입장 팁까지 확인하세요." % stats["total"])
        desc_ja = ("アメリカ村 BEYONDで行われるアイドル公演%d件を日付順にまとめました。"
                   "四ツ橋駅・心斎橋駅からのアクセス、コインロッカー・入場のヒントまで公式案内で確認できます。" % stats["total"])
        hero_sub_ko = "아메리카무라 BEYOND 공연 %d건 (오늘 %d건 · 이번 주말 %d건) · %s 기준" % (
            stats["total"], stats["today"], stats["weekend"], fmt_date_ko(today_iso))
        hero_sub_ja = "アメリカ村 BEYONDの公演%d件（今日%d件・今週末%d件）・%s時点" % (
            stats["total"], stats["today"], stats["weekend"], fmt_date_ja(today_iso))
        para1_ko = ("아메리카무라 BEYOND에서 열리는 아이돌 공연 %d건을 날짜순으로 정리했어요. "
                    "회장 위치와 가는 법, 코인락커·입장 팁은 아래 회장 안내에서 확인하세요." % stats["total"])
        para1_ja = ("アメリカ村 BEYONDで開催されるアイドル公演%d件を日付順にまとめました。"
                    "会場の場所・アクセス、コインロッカー・入場のヒントは下の会場案内で確認できます。" % stats["total"])
        upcoming_ko = "다가오는 BEYOND 공연 일정"
        upcoming_ja = "これからのBEYOND公演日程"
        venue_sec_ko = ""
        venue_sec_ja = ""
        doc_title_ja = "%s | 推しステ" % page["h1_ja"]
    else:  # today
        title = page["title"]
        desc = ("오늘(%s) 오사카에서 열리는 아이돌 라이브 %d건과 이번 주말 공연을 한눈에. "
                "지하아이돌·K-POP·일본아이돌·아티스트·오시카츠 일정을 회장·시간과 함께 확인하세요." % (
                    short_date_ko(today_iso), stats["today"]))
        desc_ja = ("今日（%s）大阪で開催されるアイドルライブ%d件と今週末の公演を1画面に。"
                   "地下アイドル・K-POP・日本アイドル・アーティスト・推し活の日程を会場・時間と一緒に確認できます。" % (
                       short_date_ja(today_iso), stats["today"]))
        hero_sub_ko = "오늘 %d건 · 내일 %d건 · 이번 주말 %d건 · %s 기준" % (
            stats["today"], len(tomorrow_evs), stats["weekend"], fmt_date_ko(today_iso))
        hero_sub_ja = "今日%d件・明日%d件・今週末%d件・%s時点" % (
            stats["today"], len(tomorrow_evs), stats["weekend"], fmt_date_ja(today_iso))
        para1_ko = ("%s 기준 오늘 오사카에서 열리는 아이돌 공연 %d건과 내일·이번 주말 일정을 모았어요. "
                    "오늘은 %d건, 이번 주말은 %d건이 예정돼 있어요." % (
                        fmt_date_ko(today_iso), stats["today"], stats["today"], stats["weekend"]))
        para1_ja = ("%s時点で、今日大阪で開催されるアイドル公演%d件と明日・今週末の日程をまとめました。"
                    "今日は%d件、今週末は%d件が予定されています。" % (
                        fmt_date_ja(today_iso), stats["today"], stats["today"], stats["weekend"]))
        upcoming_ko = ""
        upcoming_ja = ""
        venue_sec_ko = ""
        venue_sec_ja = ""
        doc_title_ja = "%s・公演日程 | 推しステ" % page["h1_ja"]

    # ---------- 목록·JSON-LD
    listed = []
    body_parts = []

    if kind == "today":
        listed = list(today_evs) + [e for e in tomorrow_evs if e not in today_evs] + [
            e for e in weekend_evs if e not in today_evs and e not in tomorrow_evs]
        head = (
            '<div class="sec-head"><h2 class="sec-title" id="h-today" %s>오늘 공연 · %s</h2>'
            '<span class="sec-count" %s>%s</span></div>'
        ) % (pa("오늘 공연 · " + short_date_ko(today_iso), "今日の公演・" + short_date_ja(today_iso)),
             esc(short_date_ko(today_iso)),
             pa("%d건" % len(today_evs), "%d件" % len(today_evs)), esc("%d건" % len(today_evs)))
        if today_evs:
            today_body = '<div class="ev-list">%s</div>' % "".join(render_card(e, guide_slug) for e in today_evs)
        else:
            today_body = _empty_note(
                "오늘은 오사카에서 열리는 공연 일정이 없어요. 내일·이번 주말 일정과 장르별 링크를 확인해 보세요.",
                "今日は大阪で開催される公演がありません。明日・今週末の日程やジャンル別リンクをご確認ください。")
        body_parts.append('<section class="day-sec" id="today" aria-labelledby="h-today">%s%s</section>' % (head, today_body))
        body_parts.append(_mini_section(
            "tomorrow", "내일 공연 · " + short_date_ko(tomorrow.isoformat()), "明日の公演・" + short_date_ja(tomorrow.isoformat()),
            tomorrow_evs,
            "내일은 오사카에서 열리는 공연 일정이 없어요.", "明日は大阪で開催される公演がありません。"))
        body_parts.append(_mini_section(
            "weekend", "이번 주말 공연 · %s ~ %s" % (short_date_ko(sat_iso), short_date_ko(sun_iso)),
            "今週末の公演・%s〜%s" % (short_date_ja(sat_iso), short_date_ja(sun_iso)),
            weekend_evs,
            "이번 주말은 오사카에서 열리는 공연 일정이 없어요.", "今週末は大阪で開催される公演がありません。"))
    else:
        listed = list(events)
        body_parts.append(_mini_section(
            "today", "오늘 공연 · " + short_date_ko(today_iso), "今日の公演・" + short_date_ja(today_iso),
            today_evs,
            "오늘은 오사카에서 열리는 이 일정이 없어요. 아래 다가오는 일정을 확인해 보세요.",
            "今日は大阪で開催される予定がありません。下の今後の日程をご確認ください。"))
        body_parts.append(_mini_section(
            "weekend", "이번 주말 공연 · %s ~ %s" % (short_date_ko(sat_iso), short_date_ko(sun_iso)),
            "今週末の公演・%s〜%s" % (short_date_ja(sat_iso), short_date_ja(sun_iso)),
            weekend_evs,
            "이번 주말에는 오사카에서 열리는 이 일정이 없어요. 아래 다가오는 일정을 확인해 보세요.",
            "今週末には大阪で開催される予定がありません。下の今後の日程をご確認ください。"))
        body_parts.append(_upcoming_html(events, today, upcoming_ko, upcoming_ja, guide_slug))
        if kind == "venue":
            guide = guides_by_name.get(page["area_ko"]) or {}
            if guide:
                body_parts.append(
                    '<section class="day-sec" id="venue-guide" aria-labelledby="h-venue-guide">'
                    '<div class="sec-head"><h2 class="sec-title" id="h-venue-guide" %s>회장 안내 · 가는 법</h2></div>'
                    '<div class="venue-guide">%s</div></section>'
                    % (pa("회장 안내 · 가는 법", "会場案内・アクセス"), _venue_info_html(guide)))
        else:
            body_parts.append(_venue_chips_html(stats["top_venues"], guides_by_name, venue_sec_ko, venue_sec_ja,
                                                venue_ja_by_ko=venue_ja_by_ko))
    body_parts.append(_related_html(page["file"]))

    # ---------- 조립
    jsonld = build_jsonld(page, title, desc, listed, venue_guides_doc, guide_slug=guide_slug)
    html_parts = [
        _head_html(page, title, desc, jsonld),
        '<body data-title-ko="%s" data-title-ja="%s" data-desc-ko="%s" data-desc-ja="%s">' % (
            esc(title), esc(doc_title_ja), esc(desc), esc(desc_ja)),
        '<div class="wrap" data-today="%s" data-page="%s">' % (esc(today_iso), esc(page["file"])),
        '  <header class="hero">',
        '    <div class="hero-top">',
        '      <a class="hero-brand hero-home-link" href="idol-stay.html" aria-label="오시스테 홈으로" data-aria-ko="오시스테 홈으로" data-aria-ja="推しステ トップへ">',
        '        <img class="hero-logo" src="assets/oshiste-mark.png" alt="오시스테" data-alt-ko="오시스테" data-alt-ja="推しステ">',
        '        <h1 %s>%s</h1>' % (pa(page["h1_ko"], page["h1_ja"]), esc(page["h1_ko"])),
        '      </a>',
        '      <div class="hero-right"><a class="home-btn" href="idol-stay.html" aria-label="홈으로" data-aria-ko="홈으로" data-aria-ja="トップへ">🏠</a><button id="lang-toggle" class="lang-btn" type="button" data-aria-ko="언어 전환" data-aria-ja="言語切替" aria-label="언어 전환">JA</button></div>',
        '    </div>',
        '    <p class="hero-sub" %s>%s</p>' % (pa(hero_sub_ko, hero_sub_ja), esc(hero_sub_ko)),
        '    <div class="hero-meta">',
        '      <a class="hero-board" href="ranking.html" %s>🏆 랭킹</a>' % pa("🏆 랭킹", "🏆 ランキング"),
        '      <a class="hero-board" href="rookies.html" %s>🌟 이달의 신인</a>' % pa("🌟 이달의 신인", "🌟 今月の新人"),
        '      <a class="hero-board" href="news.html" %s>📰 뉴스</a>' % pa("📰 뉴스", "📰 ニュース"),
        '      <a class="hero-board" href="anniversary.html" %s>🎉 기념일</a>' % pa("🎉 기념일", "🎉 記念日"),
        '      <a class="hero-board" href="free-live.html" %s>🆓 무료</a>' % pa("🆓 무료", "🆓 無銭"),
        '      <span class="hero-meta-more" id="hero-meta-more">',
        '        <a class="hero-board" href="top.html" %s>🔥 주목 TOP 10</a>' % pa("🔥 주목 TOP 10", "🔥 注目TOP10"),
        '        <a class="hero-board" href="venues.html" %s>🏟️ 회장 가이드</a>' % pa("🏟️ 회장 가이드", "🏟️ 会場ガイド"),
        '        <a class="hero-board" href="planner.html" %s>🗓️ 내 원정</a>' % pa("🗓️ 내 원정", "🗓️ 参戦予定"),
        '        <a class="hero-board" href="ads.html" %s>📣 광고·홍보·배너</a>' % pa("📣 광고·홍보·배너", "📣 広告・PR・バナー"),
        '        <a class="hero-board" href="board.html" %s>🎟️ 게시판</a>' % pa("🎟️ 게시판", "🎟️ 掲示板"),
        '        <a class="hero-board" href="shop.html" %s>🛍 굿즈·체키 주문</a>' % pa("🛍 굿즈·체키 주문", "🛍 グッズ・チェキ注文"),
        '        <a class="hero-board" href="groupbuy.html" %s>🎂 공동구매</a>' % pa("🎂 공동구매", "🎂 共同購入"),
        '        <a class="hero-board" href="oshi-board.html" %s>👑 오시 게시판</a>' % pa("👑 오시 게시판", "👑 推し掲示板"),
        '        <a class="hero-board" href="idol-stay.html" %s>🎤 공연 일정</a>' % pa("🎤 공연 일정", "🎤 公演日程"),
        '      </span>',
        '      ' + HERO_MORE_BTN_HTML,
        '    </div>',
        '  </header>',
        '  ' + _nav_html(page["file"]),
        '  <section class="landing-intro" data-aria-ko="소개" data-aria-ja="紹介" aria-label="소개">',
        '    <p %s>%s</p>' % (pa(para1_ko, para1_ja), esc(para1_ko)),
        '    <p %s>%s</p>' % (pa(page["para2_ko"], page["para2_ja"]), esc(page["para2_ko"])),
        '  </section>',
        '  ' + _stat_row(stats, "전체 일정", "全公演"),
        '  <main>',
        "    " + "\n    ".join(body_parts),
        '  </main>',
        '  ' + _footer_html(),
        '  <p class="note" %s>기준일: %s · 공연 일정·시각은 주최자 사정으로 바뀔 수 있으니 공식 페이지에서 확인해 주세요.</p>' % (
            pa("기준일: %s · 공연 일정·시각은 주최자 사정으로 바뀔 수 있으니 공식 페이지에서 확인해 주세요." % fmt_date_ko(today_iso),
               "基準日: %s・公演日・時間は主催者の都合で変わる場合があるので公式ページでご確認ください。" % fmt_date_ja(today_iso)),
            esc(fmt_date_ko(today_iso))),
        '</div>',
        '<script src="assets/landing.js?v=20261226" defer></script>',
        '</body>',
        '</html>',
        '',
    ]
    return "\n".join(html_parts)


# --------------------------------------------------------------------------- 진입점

def filter_events(events: list, page: dict, today: datetime.date, now=None) -> list:
    """페이지별 이벤트 목록 — 실제 종료 시각이 지난 공연을 뺸다.

    2027-01-01 P1 — now 를 주면 날짜가 아니라 **실제 종료 시각**(oshiste_event_end.ended_by_now)이
    지난 공연을 뺸다(새벽 종료 공연은 끝나기 전까지 유지 · 종료 시각이 지나면 즉시 제외).
    now 가 없으면(단독 실행 등) 종료일(date) 기준으로 판정한다.
    """
    matcher = page["match"]
    out = []
    for ev in events or []:
        if not isinstance(ev, dict) or not ev.get("id"):
            continue
        if not matcher(ev):
            continue
        end = str(ev.get("end") or ev.get("start") or "")
        if not end:
            continue
        if now is not None:
            if oshiste_event_end.ended_by_now(ev, now):
                continue
        elif oshiste_event_end.ended_before_day(ev, today):
            continue
        out.append(ev)
    return sorted(out, key=_sort_key)


def build_all(events: list, today: datetime.date, now=None,
              venue_guides_doc=None, guide_slug=None) -> dict:
    """{파일명: HTML}. 이벤트가 0건인 페이지는 만들지 않는다(빈 랜딩 금지)."""
    docs = {}
    for page in LANDING_PAGES:
        evs = filter_events(events, page, today, now=now)
        if not evs:
            continue
        docs[page["file"]] = render_page(page, evs, today, venue_guides_doc, guide_slug=guide_slug)
    return docs


# 일본어 전용 OGP 진입 페이지 목록 — 파일 · 도착(한국어) 페이지 · canonical(도착 페이지) · 제목 · 설명 · 본문 링크 라벨.
# (osaka-today-ja.html 은 오늘 이벤트가 있을 때만 build_ja_entry 가 만들고, 아래 4장은 항상 build_ja_entries 가 만든다.)
# canonical: 2026-12-28 GSC 중복 canonical 경고 뒤 — JS 리다이렉트 스텁은 색인할 별도 페이지가 아니라
# 도착(한국어) 페이지의 중복이므로, canonical 을 도착 페이지의 canonical URL 로 모은다(og:url 은 자기 URL 유지 — X 카드용).
JA_ENTRY_PAGES = (
    {
        "file": "idol-stay-ja.html",
        "target": "idol-stay.html",
        "ko_file": "idol-stay.html",
        "canonical": "https://oshiste.com/",
        "title": "推しステ · アイドル公演日程 × ライブ周辺のおすすめ宿",
        "desc": "K-POP・アイドル・地下アイドル・推し活の公演日程を1ページでチェック。会場周辺のおすすめ宿の空室と一緒に探せます。",
        "cta": "公演日程・おすすめ宿を見る →",
    },
    {
        "file": "rookies-ja.html",
        "target": "rookies.html",
        "ko_file": "rookies.html",
        "canonical": "https://oshiste.com/rookies.html",
        "title": "推しステ · 今月の新人アイドル公演",
        "desc": "今月・来月にデビュー・新メンバー加入・再始動した新人アイドルの公演日程をまとめてチェック。会場とアクセスも一緒に確認できます。",
        "cta": "今月の新人公演を見る →",
    },
    {
        "file": "venues-ja.html",
        "target": "venues.html",
        "ko_file": "venues.html",
        "canonical": "https://oshiste.com/venues.html",
        "title": "推しステ · 会場ガイド（ライブハウス・ホール）",
        "desc": "大阪・東京の地下アイドルのライブハウスやホールのアクセス・最寄り駅・コインロッカー・ドリンク代を公式情報でまとめた会場ガイド。",
        "cta": "会場ガイドを見る →",
    },
    {
        "file": "index-ja.html",
        "target": "idol-stay.html",
        "ko_file": "idol-stay.html",
        "canonical": "https://oshiste.com/",
        "title": "推しステ（オシステ） — アイドル公演日程 × おすすめ宿",
        "desc": "アイドル・K-POP・地下アイドルの公演日程と、ライブ会場周辺のおすすめ宿をまとめてチェック。推しステの公演スケジュールへ。",
        "cta": "推しステ 公演スケジュールを見る →",
    },
)


def _ja_entry_html(file_name: str, target: str, ko_file: str, title: str, desc: str, cta: str,
                   canonical: str = None) -> str:
    """일본어 전용 OGP 진입 페이지 1장 — <head>·OG/Twitter 메타·본문 전부 일본어(한글 0건).

    - og:image 는 일본어 전용 카드 assets/og-image-ja.png, og:locale=ja_JP.
    - 실제 방문자는 즉시 <target>?lang=ja (일본어 모드)로 이동한다. 주소에 다른 쿼리(?event=, ?cat= …)가
      있으면 그대로 들고 가고 lang=ja 만 붙인다. 표시 언어를 ja 로 저장하므로 이후 다른 페이지에서도 일본어가 유지된다.
    - 이동은 JS(window.location.replace) + 본문 링크로만 한다. <meta http-equiv="refresh"> 는 쓰지 않는다 —
      X 카드 크롤러가 meta refresh 를 따라가 한국어 도착 페이지에서 끝나면 일본어 카드가 빠진다.
    - robots noindex 는 두지 않는다(X 카드). 대신 2026-12-28 GSC '중복 페이지, Google에서 사용자와 다른 표준을 선택함' 대응으로
      canonical 을 도착(한국어) 페이지의 canonical URL 로 둔다 — 스텁은 별도 색인 대상이 아니라 도착 페이지의 중복이다.
      og:url 은 자기 URL 그대로 둔다(X 카드·공유용). hreflang 은 두지 않는다(canonical 이 다른 페이지라 언어 대체가 아님).
    """
    url = BASE_URL + file_name
    ko_url = BASE_URL + ko_file
    canon = canonical or ko_url
    t = esc(title)
    d = esc(desc)
    alt = esc(JA_ENTRY_ALT)
    # T-375: JA 진입 스텁也与 기본 구조화 데이터(WebPage · inLanguage=ja)를 가진다.
    # (전에는 JSON-LD 없음 → 검색·크롤러가 일본어 페이지 언어를 알 수 없었음)
    ja_ld = _jsonld_script({
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": url + "#webpage",
        "url": url,
        "name": title,
        "description": desc,
        "inLanguage": "ja",
        "isPartOf": {"@id": WEBSITE_ID},
    })
    html_text = (
        '<!DOCTYPE html>\n'
        '<html lang="ja" data-lang="ja">\n'
        '<head>\n'
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
        '  <meta name="theme-color" content="#F2789B">\n'
        '  <title>%s</title>\n'
        '  <meta name="description" content="%s">\n'
        '  <link rel="canonical" href="%s">\n'
        '  <link rel="icon" type="image/png" href="assets/oshiste-mark.png">\n'
        '  <link rel="manifest" href="manifest.webmanifest">\n'
        '  <link rel="apple-touch-icon" sizes="180x180" href="assets/icons/apple-touch-icon.png">\n'
        '  <meta property="og:type" content="website">\n'
        '  <meta property="og:url" content="%s">\n'
        '  <meta property="og:title" content="%s">\n'
        '  <meta property="og:description" content="%s">\n'
        '  <meta property="og:image" content="%s">\n'
        '  <meta property="og:image:width" content="1200">\n'
        '  <meta property="og:image:height" content="630">\n'
        '  <meta property="og:image:alt" content="%s">\n'
        '  <meta property="og:site_name" content="%s">\n'
        '  <meta property="og:locale" content="ja_JP">\n'
        '  <meta name="twitter:card" content="summary_large_image">\n'
        '  <meta name="twitter:title" content="%s">\n'
        '  <meta name="twitter:description" content="%s">\n'
        '  <meta name="twitter:image" content="%s">\n'
        '  <meta name="twitter:image:alt" content="%s">\n'
        '  %s\n'
        '  <link rel="stylesheet" href="assets/landing.css?v=20261230a">\n'
        '  <script src="assets/lang-detect.js?v=20261226"></script>\n'
        '  <script>\n'
        '    (function () {\n'
        '      // 日本語リンクから来た人は端末の言語に関係なく日本語で開始する。\n'
        '      try { if (window.OshisteLang && window.OshisteLang.save) window.OshisteLang.save("ja"); } catch (e) {}\n'
        '      try {\n'
        '        var query = (window.location.search || "").replace(/^\\?/, "").split("&");\n'
        '        var rest = [];\n'
        '        for (var i = 0; i < query.length; i++) {\n'
        '          if (!query[i] || query[i] === "lang" || query[i].indexOf("lang=") === 0) continue;\n'
        '          rest.push(query[i]);\n'
        '        }\n'
        '        rest.push("lang=ja");\n'
        '        if (window.location.hash) rest[rest.length - 1] += window.location.hash;\n'
        '        window.location.replace("%s?" + rest.join("&"));\n'
        '      } catch (e) {}\n'
        '    })();\n'
        '  </script>\n'
        '</head>\n'
        '<body>\n'
        '  <main class="wrap">\n'
        '    <section class="hero">\n'
        '      <h1>%s</h1>\n'
        '      <p>%s</p>\n'
        '      <p><a href="%s?lang=ja">%s</a></p>\n'
        '      <p>自動で移動しない場合は上のリンクを押してください。</p>\n'
        '    </section>\n'
        '  </main>\n'
        '</body>\n'
        '</html>\n'
    ) % (
        t, d, canon, url, t, d, OG_IMAGE_JA, alt,
        esc(JA_ENTRY_SITE_NAME), t, d, OG_IMAGE_JA, alt, ja_ld, esc(target), t, d, esc(target), esc(cta),
    )
    return html_text


def build_ja_entries(events: list = None, today: datetime.date = None) -> dict:
    """日本語専用 OGP 入口ページ 4 枚(idol-stay-ja · rookies-ja · venues-ja · index-ja) → {파일: HTML}."""
    return {
        spec["file"]: _ja_entry_html(spec["file"], spec["target"], spec["ko_file"],
                                     spec["title"], spec["desc"], spec["cta"],
                                     canonical=spec.get("canonical"))
        for spec in JA_ENTRY_PAGES
    }


# 2027-01-01 P1 — https://oshiste.com/ads-ja.html 가 404 였다. 다른 -ja 진입 페이지와 같은 셸을 둔다.
#  · JA_ENTRY_PAGES 에는 넣지 않는다(그 4장 목록을 그리는 테스트가 그대로 유지되게 별도 생성기로 둔다).
#  · 실제 방문자는 즉시 ads.html?lang=ja 로 이동(ads.html 의 OshisteLang.detect 가 ?lang=ja 를 읽고 저장한다).
ADS_JA_FILE = "ads-ja.html"
ADS_JA_TITLE = "推しステ · 広告・PR・バナー募集"
ADS_JA_DESC = "推しステでバナー広告・PR・公式提携を募集しています。アイドルファンと公演の観客に直接届く枠です。"
ADS_JA_CTA = "広告・PR・バナーのご案内を見る →"


def build_ads_ja_entry() -> str:
    """ads.html 의 일본어 진입 셸(ads-ja.html) HTML."""
    return _ja_entry_html(ADS_JA_FILE, "ads.html", "ads.html", ADS_JA_TITLE, ADS_JA_DESC, ADS_JA_CTA,
                          canonical=BASE_URL + "ads.html")


def build_ja_entry(events: list, today: datetime.date) -> str:
    """일본어 전용 진입 페이지(osaka-today-ja.html) HTML. 오늘 페이지에 이벤트가 없으면 빈 문자열.

    - <title>·<head> 메타·OG/Twitter 가 전부 일본어(한글 글자 0건) — X 크롤러가 일본어 카드를 읽는다.
    - og:image 는 일본어 전용 카드 assets/og-image-ja.png.
    - 실제 방문자는 즉시 osaka-today.html?lang=ja (일본어 모드)로 이동한다. 페이지를 여는 순간
      표시 언어를 ja 로 저장하고, 도착 페이지의 landing.js 가 ?lang=ja 를 소비하므로
      이후 다른 페이지에서도 일본어가 유지된다. 도착 페이지의 KO 토글은 그대로 동작한다.
    - 이동은 JS(window.location.replace) + 본문 링크로만 한다. <meta http-equiv="refresh"> 는 쓰지 않는다 —
      2026-12-26 X 카드 크롤러가 meta refresh 를 따라가 한국어 도착 페이지(og:url=osaka-today.html)에서
      끝나 버려 링크 미리보기 카드가 통째로 빠졌다(일본어 카드가 안 붙음). 크롤러가 이 페이지의
      일본어 og/twitter 메타를 그대로 읽어야 카드가 붙는다.
    - robots noindex / 다른 페이지를 가리키는 canonical 도 두지 않는다(2026-12-26 같은 날 제거) —
      그 둘이 있으면 X 가 카드를 붙이지 않는 것 아니냐는 단서가 있어, 카드가 붙는 것만 확인하고
      자기 URL 을 canonical·og:url 로 가진 일반 페이지처럼 둔다.
    """
    if not filter_events(events, TODAY_PAGE, today):
        return ""
    return _ja_entry_html(JA_ENTRY_FILE, "osaka-today.html", "osaka-today.html",
                          JA_ENTRY_TITLE, JA_ENTRY_DESC, "今日の大阪アイドル公演日程を見る →",
                          canonical=BASE_URL + "osaka-today.html")


def main(argv=None) -> int:
    """수동 실행 — data/idol_planner_events.json 로 랜딩 페이지들을 다시 만든다."""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(base, "data", "idol_planner_events.json"), encoding="utf-8") as fh:
        planner = json.load(fh)
    try:
        with open(os.path.join(base, "data", "venue_guides.json"), encoding="utf-8") as fh:
            guides = json.load(fh)
    except (OSError, ValueError):
        guides = None
    today_s = str(planner.get("generatedAt") or "")[:10]
    today = _date(today_s) or datetime.datetime.now(
        datetime.timezone(datetime.timedelta(hours=9))).date()
    docs = build_all(planner.get("events") or [], today, None, guides, guide_slug=None)
    ja_entry = build_ja_entry(planner.get("events") or [], today)
    if ja_entry:
        docs[JA_ENTRY_FILE] = ja_entry
    for name, text in build_ja_entries(planner.get("events") or [], today).items():
        docs[name] = text
    docs[ADS_JA_FILE] = build_ads_ja_entry()
    changed = []
    for name, text in docs.items():
        path = os.path.join(base, name)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
        changed.append(name)
    print("LANDING files=%d: %s" % (len(changed), ", ".join(changed)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
