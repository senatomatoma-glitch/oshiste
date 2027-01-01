#!/usr/bin/env python3
"""오시스테 🆓 무료 라이브 (無銭ライブ) — 무료·조건부 ¥0 공연 자동 분류 → data/idol_free_lives.json + free-live.html.

- 입력은 공개 데이터뿐이다: data/idol_planner_events.json 의 공개 이벤트(오늘 이후)와
  수집 원본(data/idol_events.json · idol_events_auto.json · idol_portal_events.json)의 요금 문구(price/price_ja).
  신규 수집·외부 요청 없음(크레딧 0).
- 분류는 **제목·요금 문구의 근거만** 쓴다(추정 금지):
    complete    — 일반 관람객 누구나 무료: 無銭 / 観覧無料 / 入場無料 / フリーライブ / FREE LIVE / 一般 ¥0 /
                  通常 ¥0 / 우선(adv) ¥0 / 전매·당일 ¥0 / 当日券 ¥0 / 観覧無料 등
    conditional — 조건부 ¥0: 女性 / 新規 / 学生 / 誕生日 / 友達·紹介 / 後方 / 男性限定(MEN'S) / 先着N名 /
                  조건 미확인 ¥0 티켓(LivePocket 의 '¥0〜' 등)
    excluded    — 오탐 제외: 실제 유료 공연에 붙은 부가 안내만 있는 경우
                  (ADV ¥3,500 + 中学生以下無料 / 小学生以下 무료 / 18歳未満 0円 / ドリンク無料 / 再入場無料 등)
- `+1D` 별도 여부와 금액(알 수 있을 때)을 배지로 표시한다.
- KO/JA 두 언어(data-ko/data-ja + assets/landing.js 토글). KO 칸에는 일본어 0건, JA 칸에는 한글 0건.
- 종료된 공연(end < today JST)은 자동 제외한다.
- `<idol-stay.html?event=<id>>` 상세 딥링크, 외부 티켓/상세 링크, `free-live.html?event=<id>` 공유 딥링크.

표준 라이브러리만 쓴다.
"""
from __future__ import annotations

import datetime
import html
import json
import os
import re
import sys

import oshiste_event_patches
import oshiste_event_end
import oshiste_landing as landing
import oshiste_rookies as rookies
from idol_ja_ko import ja_to_ko

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JST = datetime.timezone(datetime.timedelta(hours=9))

BASE_URL = "https://oshiste.com/"
WEBSITE_ID = BASE_URL + "idol-stay.html#website"
PAGE_FILE = "free-live.html"
JA_STUB_FILE = "free-live-ja.html"
JSON_REL = os.path.join("data", "idol_free_lives.json")
JSON_PATH = os.path.join(BASE, JSON_REL)
PLANNER_PATH = os.path.join(BASE, "data", "idol_planner_events.json")
RAW_SOURCE_FILES = (
    os.path.join(BASE, "data", "idol_events.json"),
    os.path.join(BASE, "data", "idol_events_auto.json"),
    os.path.join(BASE, "data", "idol_portal_events.json"),
)

OG_IMAGE = landing.OG_IMAGE
OG_ALT = landing.OG_ALT
SITE_NAME = landing.SITE_NAME
# 2026-12-29 라운드7 — free-live-ja.html (일본어 OGP 스텁) 전용 메타. 다른 -ja 진입 페이지와 같은 일본어 표기를 쓴다.
# (한국어 원문 free-live.html 은 OG_ALT·SITE_NAME 그대로.)
JA_OG_ALT = landing.JA_ENTRY_ALT
JA_SITE_NAME = landing.JA_ENTRY_SITE_NAME
AUTHOR = landing.AUTHOR
GSC_TOKEN = landing.GSC_TOKEN
GA_ID = landing.GA_ID
SITE_DESC = landing.SITE_DESC

TITLE_KO = "오시스테 · 🆓 무료 라이브 — 오사카·도쿄 무료 아이돌 라이브 일정"
TITLE_JA = "推しステ · 🆓 無銭ライブ — 大阪・東京の無料アイドルライブ日程"
DESC_KO = ("오사카·도쿄를 중심으로 무료로 볼 수 있는 아이돌 라이브 일정을 모았어요. "
           "완전 무료와 조건부 ¥0(여성·신규·학생 등)를 나눠 보여 주고, +1D 별도 여부·조건 배지·회장·요금 안내까지 "
           "한눈에 확인하세요.")
DESC_JA = ("大阪・東京を中心に、無料で観られるアイドルのライブ・無銭ライブ・フリーライブの日程をまとめました。"
           "完全無料と条件付き¥0（女性・新規・学生など）を分けて表示し、+1D別途の有無・条件バッジ・会場・料金案内まで"
           "一目で確認できます。")
H1_EMOJI = "🆓"
H1_TEXT_KO = "무료 라이브"
H1_TEXT_JA = "無銭ライブ"
H1_KO = H1_EMOJI + " " + H1_TEXT_KO
H1_JA = H1_EMOJI + " " + H1_TEXT_JA
# 상단 탭 바 문구 (test_oshiste_nav_order.py 의 ORDER 와 같은 문자열이어야 한다)
NAV_KO = "🆓 무료"
NAV_JA = "🆓 無銭"

JA_RE = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
HANGUL_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")

# --------------------------------------------------------------------------- 분류 규칙

# 제목에 '무료 공연'임을 직접 말하는 표현 (一般 관람객 대상).
TITLE_FREE_RE = re.compile(
    r"無銭|無料|フリーライブ|フリーライヴ|FREELIVE|FREE\s*LIVE|free\s*live|무료|"
    r"[¥￥]\s*0(?![0-9])|(?<![0-9])0\s*円",
    re.I,
)
# 요금 문구 안의 '무료/0엔' 토큰. (숫자 안의 0円 — 예: D代700円 — 는 잡지 않는다)
# 2026-12-30 #114428 — 공식 보강 가격의 KO 표기('18세 미만 무료')도 같은 문맥 판정을 타도록 무료를 추가한다.
FREE_TOKEN_RE = re.compile(r"無料|무료|[¥￥]\s*0(?![0-9])|(?<![0-9])0\s*円")

# 조건(자격 제한) 키워드 — 같은 문맥(토큰 앞 60자 이내, 문장 부호 경계)에서만 쓴다.
CONDITION_PATTERNS = (
    ("female", re.compile(r"女性|女子|レディース|LADIES", re.I)),
    ("new", re.compile(r"新規|ご新規|また会えたね|또 만났네|はじめて|初めて|初来", re.I)),
    ("student", re.compile(r"学生|学割")),
    ("birthday", re.compile(r"誕生日|生誕|バースデー|BIRTHDAY", re.I)),
    ("friend", re.compile(r"友達|友人|(?<!自己)紹介|同伴")),
    # 小学生以下·中学生以下·18歳未満·18세 미만·未就学児 무료는 유료 공연의 부가 안내(오탐)로 본다.
    ("minor", re.compile(r"小学生|中学生|高校生|18歳未満|18세\s*미만|未成年|未就学|幼児|子ども|こども|親子|キッズ|KIDS|4歳|4세|초등", re.I)),
    ("rear", re.compile(r"後方")),
    ("mens", re.compile(r"MEN'?S|メンズ|男性限定|男子限定", re.I)),
    ("first_n", re.compile(r"先着\s*\d+\s*名")),
    ("pair", re.compile(r"ペア|カップル")),
)
# 일반 관람객 대상(무료) 표시 — 一般/通常/전매/당일/ADV/DOOR/観覧/입장 등.
GENERAL_RE = re.compile(r"一般|通常|全員|前売|当日|ADV|DOOR|観覧|入場", re.I)
COMPLETE_PHRASE_RE = re.compile(r"観覧無料|入場無料|全員無料")

# +1D(드링크) 별도 표시
# 관람入场과 무관한 '무료' 부가 안내(재입장·드링크·주차·로커·체키 등) — 오탐 제외.
NON_ADMISSION_RE = re.compile(
    r"(?:再入場|ドリンク|ドリンク代|駐車|パーキング|コインロッカー|ロッカー|チェキ|グッズ|物販|飲食)[^\s、。/]{0,4}無料"
)
DRINK_RE = re.compile(
    r"(?<![0-9A-Za-z])[12]\s*D(?![0-9A-Za-z])|1\s*ドリンク|1\s*Drink|１\s*ドリンク|"
    r"ワンドリ|ﾜﾝﾄﾞﾘ|ドリンク代|ドリンク別|D代|[12]\s*ドリンク|[12]\s*Drink",
    re.I,
)
DRINK_YEN_RE = re.compile(
    r"(?:ドリンク(?:代|代金)?|D代|[12]\s*D|[12]\s*Drink|[12]\s*ドリンク|ﾜﾝﾄﾞﾘ|ワンドリ)"
    r"[^\d¥￥]{0,12}[¥￥]?\s*(\d{2,4})"
)

# 조건 배지 라벨 (KO, JA)
CONDITION_LABELS = {
    "female": ("여성 무료", "女性無料"),
    "new": ("신규·첫방문 무료", "新規・初回無料"),
    "student": ("학생 무료", "学生無料"),
    "birthday": ("생일 무료", "誕生日無料"),
    "friend": ("친구·소개 무료", "友達・紹介無料"),
    "rear": ("후방석 한정", "後方席限定"),
    "mens": ("남성 한정", "男性限定"),
    "first_n": ("선착 한정", "先着限定"),
    "pair": ("페어·커플", "ペア・カップル"),
    "unknown0": ("¥0 티켓 (조건 미확인)", "¥0チケット（条件未確認）"),
}
KIND_LABELS = {"complete": ("완전 무료", "完全無料"), "conditional": ("조건부 ¥0", "条件付き¥0")}
REGION_GROUPS = (("tokyo", "도쿄", "東京"), ("osaka", "오사카", "大阪"), ("other", "기타", "その他"))
REGION_LABELS = {key: (ko, ja) for key, ko, ja in REGION_GROUPS}

_BOUNDARIES = "。、\n；;"
_URL_RE = re.compile(r"https?://\S+")


def esc(value) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def pa(ko: str, ja: str) -> str:
    return 'data-ko="%s" data-ja="%s"' % (esc(ko), esc(ja))


def paa(ko: str, ja: str) -> str:
    return 'data-aria-ko="%s" data-aria-ja="%s"' % (esc(ko), esc(ja))


def _window_start(text: str, pos: int) -> int:
    start = 0
    for ch in _BOUNDARIES:
        i = text.rfind(ch, 0, pos)
        if i + 1 > start:
            start = i + 1
    return max(start, pos - 60)


def _qualifiers(text: str, start: int, pos: int):
    """토큰(pos) 앞 문맥의 자격 키워드 목록 [(abs_start, abs_end, kind, key)]."""
    seg = text[start:pos + 4]
    out = []
    for key, rx in CONDITION_PATTERNS:
        for m in rx.finditer(seg):
            if start + m.start() < pos:
                out.append((start + m.start(), start + m.end(), "cond", key))
    for m in GENERAL_RE.finditer(seg):
        if start + m.start() < pos:
            out.append((start + m.start(), start + m.end(), "general", "general"))
    for m in COMPLETE_PHRASE_RE.finditer(seg):
        if start + m.start() < pos:
            out.append((start + m.start(), start + m.end(), "phrase", "phrase"))
    out.sort(key=lambda q: (q[0], q[1]))
    return out


def _classify_token(text: str, pos: int):
    """무료 토큰 하나의 문맥 판정 → (general|conditional|excluded|bare, [cond keys])."""
    start = _window_start(text, pos)
    quals = _qualifiers(text, start, pos)
    if not quals:
        return ("bare", [])
    last = quals[-1]
    if last[2] == "cond":
        last_other = max([q[1] for q in quals if q[2] in ("general", "phrase")] or [start])
        conds = [q[3] for q in quals if q[2] == "cond" and q[0] >= last_other]
        if "minor" in conds:
            return ("excluded", ["minor"])
        return ("conditional", sorted(set(conds)))
    if last[2] == "phrase":
        # '中学生以下の方は入場無料' 처럼 바로 앞에 조건이 붙으면 조건부(또는 오탐 제외).
        near = [q[3] for q in quals if q[2] == "cond" and q[1] >= last[0] - 14]
        if near:
            if "minor" in near:
                return ("excluded", ["minor"])
            return ("conditional", sorted(set(near)))
        return ("general", [])
    return ("general", [])


def classify_price(text: str):
    """요금 문구 전체 판정 → (kind, conds) 또는 None."""
    text = text or ""
    if not text.strip():
        return None
    nonadm = [(m.start(), m.end()) for m in NON_ADMISSION_RE.finditer(text)]
    occ = []
    for m in FREE_TOKEN_RE.finditer(text):
        if any(s <= m.start() < e for s, e in nonadm):
            occ.append(("excluded", ["non-admission"]))
        else:
            occ.append(_classify_token(text, m.start()))
    if not occ:
        return None
    if any(k == "general" for k, _ in occ):
        return ("complete", [])
    cond_occ = sorted({c for k, cs in occ if k == "conditional" for c in cs})
    if cond_occ:
        return ("conditional", cond_occ)
    if any(k == "excluded" for k, _ in occ):
        reasons = sorted({c for k, cs in occ if k == "excluded" for c in cs})
        return ("excluded", reasons or ["minor"])
    if any(k == "bare" for k, _ in occ):
        return ("conditional", ["unknown0"])
    return None


def classify_title(title: str):
    """제목 판정 → (kind, conds) 또는 None."""
    title = title or ""
    if not TITLE_FREE_RE.search(title):
        return None
    conds = [key for key, rx in CONDITION_PATTERNS if rx.search(title)]
    if "minor" in conds:
        return ("excluded", ["minor"])
    if conds:
        return ("conditional", sorted(set(conds)))
    return ("complete", [])


def classify_event(title: str, price_text: str = "", walk_text: str = ""):
    """제목 → 요금 → 당일권 안내 순으로 분류. 반환: (kind, conds) | None."""
    t = classify_title(title)
    if t is not None:
        return t
    p = classify_price(price_text)
    w = classify_price(walk_text)
    if p is not None:
        if p[0] in ("complete", "excluded"):
            return p
        if w is not None and w[0] == "complete":
            return w
        return p
    if w is not None:
        if w[0] in ("complete", "conditional"):
            return w
    return None


def detect_plus1d(text: str):
    """(+1D 별도 여부, 금액 int|None)."""
    text = text or ""
    if not DRINK_RE.search(text):
        return (False, None)
    m = DRINK_YEN_RE.search(text)
    yen = None
    if m:
        try:
            v = int(m.group(1))
            if 100 <= v <= 2000:
                yen = v
        except ValueError:
            yen = None
    return (True, yen)


# --------------------------------------------------------------------------- 표시 문자열

_FEE_KO_TERMS = (
    ("観覧無料", "관람 무료"), ("入場無料", "입장 무료"), ("全員無料", "전원 무료"),
    ("お誕生日", "생일"), ("誕生日", "생일"), ("無料", "무료"), ("別途必要", "별도 필요"),
    ("別途", "별도"), ("必要", "필요"), ("当日券", "당일권"), ("当日", "당일"),
    ("前売", "사전 판매"), ("女性", "여성"), ("新規", "신규"), ("学生", "학생"),
    ("後方ご新規様", "후방 신규 손님"), ("優先入場", "우선 입장"), ("優先", "우선"),
    ("一般", "일반"), ("通常", "보통"), ("前方", "전방"), ("後方", "후방"),
    ("カメコエリア", "카메코 에어리어"), ("エリア", "에어리어"), ("ハイタッチ券", "하이터치권"),
    ("囲みチェキ付き", "둘러싸 체키 포함"), ("券売状況", "권매 상황"),
    ("D代", "드링크비 "), ("ドリンク代", "드링크비 "), ("ドリンク", "드링크"),
    ("別", "별"), ("円", "엔"),
)


def _clean_price_text(value: str) -> str:
    s = _URL_RE.sub("", str(value or ""))
    s = re.sub(r"\s+", " ", s).strip()
    s = s.strip(" /")
    if len(s) > 140:
        s = s[:139].rstrip() + "…"
    return s


def fee_note_ko(ja_text: str) -> str:
    out = str(ja_text or "")
    for key, val in _FEE_KO_TERMS:
        out = out.replace(key, val)
    out = ja_to_ko(out)
    # 남은 일본어 글자(드문 표기)는 지운다 — KO 칸에 일본어 0건 규칙.
    out = JA_RE.sub("", out)
    return re.sub(r"\s+", " ", out).strip()


def _is_source_tour(text: str) -> bool:
    t = str(text or "").strip()
    if not t:
        return True
    return ("출처" in t) or ("出典" in t) or ("공식 스케줄" in t) or ("公式スケジュール" in t)


def _display_title(ev: dict):
    """(KO 제목, JA 제목) — 출처·공식 스케줄 라벨(tour)은 제목에서 뺀다."""
    tour_ko = str(ev.get("tourKo") or "").strip()
    tour_ja = str(ev.get("tourJa") or "").strip()
    artist_ko = str(ev.get("artistKo") or "").strip()
    artist_ja = str(ev.get("artistJa") or "").strip()
    ko = artist_ko if _is_source_tour(tour_ko) else (tour_ko + " " + artist_ko).strip()
    ja = artist_ja if _is_source_tour(tour_ja) else (tour_ja + " " + artist_ja).strip()
    return (ko, ja)


def region_group(region: str) -> str:
    r = str(region or "").strip().lower()
    if r == "tokyo":
        return "tokyo"
    if r == "osaka":
        return "osaka"
    return "other"


def _dday_label(start: str, today: datetime.date) -> str:
    try:
        d = datetime.date.fromisoformat(str(start))
    except ValueError:
        return ""
    days = (d - today).days
    if days == 0:
        return "D-DAY"
    return ("D-%d" % days) if days > 0 else ("D+%d" % (-days))


def _safe_url(value) -> str:
    url = str(value or "").strip()
    if url.startswith("https://") or url.startswith("http://"):
        return url
    return ""


# --------------------------------------------------------------------------- 수집·분류


def _patched_raw(ev: dict) -> dict:
    """원본 이벤트에 공식 확인값(sync_idol_stay.EVENT_FIELD_PATCHES)을 씌운 사본.

    CI(sync_idol_stay)는 수집한 이벤트에 apply_event_patches 를 적용한 뒤 free-live 를 만들지만,
    체크인된 원본 JSON(idol_portal_events.json 등)은 보강 전 값(price 빈 값)을 그대로 둔다.
    단독 실행(`python3 scripts/oshiste_free_live.py`)·결정성 테스트도 같은 표를 읽어야
    CI 자동싱크와 건수·내용이 완전히 같아진다(원본 dict 는 건드리지 않는다).
    """
    patch = oshiste_event_patches.EVENT_FIELD_PATCHES.get(str(ev.get("id") or ""))
    if not patch:
        return ev
    merged = dict(ev)
    merged.update(patch)
    return merged


def raw_price_index(curated, auto_events, portal_events) -> dict:
    """id → 원본 이벤트(요금 문구 price/price_ja 포함 · 공식 확인값 보강 후)."""
    out = {}
    for ev in list(curated or []):
        if isinstance(ev, dict) and ev.get("id"):
            out[str(ev["id"])] = _patched_raw(ev)
    for ev in list(auto_events or []):
        if isinstance(ev, dict) and ev.get("id"):
            out[str(ev["id"])] = _patched_raw(ev)
    for ev in list(portal_events or []):
        if isinstance(ev, dict) and ev.get("id"):
            out[str(ev["id"])] = _patched_raw(ev)
    return out


def _price_texts(raw_ev: dict):
    """(요금 원문 JA, 요금 원문 KO) — 원본의 price_ja 우선, 없으면 price."""
    price = str(raw_ev.get("price") or "").strip()
    price_ja = str(raw_ev.get("price_ja") or "").strip()
    ja = _clean_price_text(price_ja or price)
    ko = _clean_price_text(price or price_ja)
    return (ja, ko, price, price_ja)


def collect(planner_events, raw_index: dict, today: datetime.date, now: datetime.datetime = None):
    """planner 이벤트(공개 색인)를 원본 요금과 합쳐 무료 라이브 문서를 만든다.

    2027-01-01 P1 — now 를 주면 날짜가 아니라 실제 종료 시각(oshiste_event_end.ended_by_now)이 지난 공연을 뺸다.
    """
    events = []
    excluded = []
    for ev in planner_events or []:
        if not isinstance(ev, dict):
            continue
        eid = str(ev.get("id") or "")
        if not eid:
            continue
        start = str(ev.get("start") or "")
        end = str(ev.get("end") or start)
        if not start:
            continue
        if (oshiste_event_end.ended_by_now(ev, now) if now is not None
                else oshiste_event_end.ended_before_day(ev, today)):  # 종료된 공연 제외(실제 종료 시각 기준)
            continue
        raw_ev = raw_index.get(eid) or {}
        title_ko, title_ja = _display_title(ev)
        price_ja, price_ko, raw_price, raw_price_ja = _price_texts(raw_ev)
        # 분류·배지 판정은 일본어 원문(요금·제목) 기준.
        price_all = " / ".join([x for x in (raw_price_ja, raw_price) if x and x != raw_price_ja])
        walk_ja = str(ev.get("walkInNoteJa") or "").strip()
        walk_ko = str(ev.get("walkInNoteKo") or "").strip()
        walk_text = " ".join([x for x in (walk_ja, walk_ko) if x])
        result = classify_event(title_ja or title_ko, price_all, walk_text)
        if result is None:
            continue
        kind, conds = result
        if kind == "excluded":
            excluded.append({
                "id": eid,
                "titleJa": title_ja,
                "titleKo": title_ko,
                "start": start,
                "reason": ",".join(conds) or "minor",
            })
            continue
        plus1d, drink_yen = detect_plus1d(" ".join([title_ja, price_all, walk_text]))
        fee_text = price_ja or price_ko
        events.append({
            "id": eid,
            "kind": kind,
            "conditions": list(conds),
            "regionGroup": region_group(ev.get("region")),
            "regionKo": str(ev.get("regionKo") or ""),
            "regionJa": str(ev.get("regionJa") or ""),
            "start": start,
            "end": end,
            "t0": str(ev.get("t0") or ""),
            "t1": str(ev.get("t1") or ""),
            "allDay": bool(ev.get("allday")),
            "titleKo": title_ko,
            "titleJa": title_ja,
            "venueKo": str(ev.get("venueKo") or ""),
            "venueJa": str(ev.get("venueJa") or ""),
            "timeKo": str(ev.get("timeKo") or ""),
            "timeJa": str(ev.get("timeJa") or ""),
            "map": _safe_url(ev.get("map")),
            "detailUrl": _safe_url(ev.get("detailUrl")),
            "ticketUrl": _safe_url(ev.get("ticketUrl")),
            "organizerUrl": _safe_url(ev.get("organizerUrl")),
            "organizerName": str(ev.get("organizerName") or ""),
            "priceJpy": ev.get("priceJpy") if isinstance(ev.get("priceJpy"), int) else None,
            "walkIn": str(ev.get("walkIn") or ""),
            "walkInNoteKo": walk_ko,
            "walkInNoteJa": walk_ja,
            "feeNoteKo": fee_note_ko(fee_text),
            "feeNoteJa": fee_text,
            "plus1d": bool(plus1d),
            "drinkYen": drink_yen,
            "source": "portal" if ev.get("portal") else ("auto" if ev.get("auto") else "curated"),
        })
    events.sort(key=lambda e: (e["start"], e["t0"] or "99:99", e["regionGroup"], e["id"]))
    counts = {
        "total": len(events),
        "complete": sum(1 for e in events if e["kind"] == "complete"),
        "conditional": sum(1 for e in events if e["kind"] == "conditional"),
        "excluded": len(excluded),
        "plus1d": sum(1 for e in events if e["plus1d"]),
        "byRegion": {key: 0 for key, _, _ in REGION_GROUPS},
        "byRegionKind": {key: {"complete": 0, "conditional": 0} for key, _, _ in REGION_GROUPS},
    }
    for e in events:
        counts["byRegion"][e["regionGroup"]] += 1
        counts["byRegionKind"][e["regionGroup"]][e["kind"]] += 1
    window = {"from": events[0]["start"] if events else None, "to": events[-1]["end"] if events else None}
    return {
        "schema": 1,
        "generatedAt": None,
        "today": today.isoformat(),
        "counts": counts,
        "window": window,
        "excluded": excluded,
        "events": events,
    }


# --------------------------------------------------------------------------- HTML

_FL_STYLE = """
    /* 🆓 무료 라이브 전용 — landing.css 공용 토큰/헤더/푸터 위에 카드만 얹는다 */
    .hero h1 .hero-emoji {
      display: inline-block; margin-right: 0.1em;
      background: none; -webkit-background-clip: border-box; background-clip: border-box;
      -webkit-text-fill-color: initial; color: initial;
      font-family: "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif;
    }
    .fl-stats { grid-template-columns: repeat(3, minmax(0, 1fr)); }
    .fl-controls { display: flex; flex-direction: column; align-items: stretch; gap: 6px; margin: 2px 0 10px; }
    .fl-row { display: flex; align-items: flex-start; gap: 6px; }
    .fl-row-label {
      flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center;
      min-width: 40px; height: 24px; margin-top: 10px; padding: 0 8px; border-radius: 999px;
      background: var(--bg-soft); color: var(--muted); font-size: 11px; font-weight: 800;
      line-height: 1; letter-spacing: 0.02em; white-space: nowrap;
    }
    .fl-regions, .fl-kinds { display: flex; flex-wrap: wrap; gap: 6px; flex: 1 1 auto; min-width: 0; }
    .fl-chip {
      display: inline-flex; align-items: center; justify-content: center; min-height: 34px; padding: 0 12px;
      border-radius: 999px; border: 1.5px solid var(--line); background: #fff; color: var(--ink);
      font-family: var(--font-body); font-size: 12px; font-weight: 800; line-height: 1.2; cursor: pointer;
      white-space: nowrap;
    }
    .fl-chip.on { border-color: var(--accent); background: var(--pink-soft); color: var(--accent-strong); }
    .fl-chip.zero { opacity: 0.45; }
    .fl-chip.fl-kind-chip.on.complete-on { border-color: var(--mint); background: var(--mint-soft); color: var(--mint-strong); }
    .fl-result { margin: 0 0 10px; font-size: 12px; font-weight: 700; color: var(--muted); line-height: 1.4; }
    .fl-result:empty { display: none; }
    .fl-list { display: grid; gap: 12px; margin: 0 0 14px; }
    .fl-card {
      background: var(--bg-elev); border: 1.5px solid var(--line); border-radius: 18px;
      padding: 12px 14px; box-shadow: var(--shadow-sm); min-width: 0;
      scroll-margin-top: 12px;
    }
    .fl-card.fl-focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--pink-soft), var(--shadow-sm); }
    .fl-card[hidden] { display: none; }
    .fl-head { display: flex; flex-wrap: wrap; align-items: center; gap: 5px 6px; margin-bottom: 7px; }
    .fl-badge {
      display: inline-flex; align-items: center; border-radius: 999px; padding: 3px 10px;
      font-size: 11px; font-weight: 800; line-height: 1.2; white-space: nowrap;
    }
    .fl-badge.complete { background: linear-gradient(135deg, #2e9c82 0%, #68c3a8 100%); color: #fff; }
    .fl-badge.conditional { background: linear-gradient(135deg, #f2789b 0%, #ff9a6b 100%); color: #fff; }
    .fl-badge.oned {
      background: var(--amber-soft); color: var(--amber-strong); border: 1px solid #FFD3A6;
    }
    .fl-date { font-family: var(--font-mono); font-size: 12.5px; font-weight: 700; color: var(--accent-strong); white-space: nowrap; }
    .fl-dday {
      font-family: var(--font-mono); font-size: 11px; font-weight: 700; color: var(--mint-strong);
      background: var(--mint-soft); border: 1px solid var(--mint); border-radius: 999px; padding: 2px 8px;
      white-space: nowrap;
    }
    .fl-region-tag {
      margin-left: 0; font-size: 10.5px; font-weight: 800; color: var(--muted);
      background: var(--bg-soft); border: 1px solid var(--line); border-radius: 999px; padding: 2px 8px;
      white-space: nowrap;
    }
    /* 제목 줄바꿈 — break-word 로 끝 `!`/`!!` 한 글자만 다음 줄로 떨어지지 않게 한다(anywhere 금지) */
    .fl-title { margin: 0 0 5px; font-family: var(--font-display); font-size: 16px; line-height: 1.35; color: var(--ink); word-break: keep-all; overflow-wrap: break-word; }
    .fl-meta { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; margin: 0 0 4px; font-size: 12.5px; color: var(--ink); }
    .fl-venue { font-weight: 800; }
    .fl-time { font-family: var(--font-mono); font-size: 11.5px; color: var(--muted); font-weight: 600; }
    .fl-conds { display: flex; flex-wrap: wrap; gap: 5px; margin: 5px 0 0; }
    .fl-conds:empty { display: none; }
    .fl-cond {
      display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
      border: 1px solid #F5C2D0; background: #FFF3F7; color: var(--accent-strong);
      font-size: 11px; font-weight: 800; line-height: 1.35; white-space: nowrap;
    }
    .fl-fee { margin: 6px 0 0; font-size: 11.5px; color: var(--muted); line-height: 1.5; overflow-wrap: anywhere; }
    .fl-fee:empty { display: none; }
    .fl-fee b { color: var(--ink); font-weight: 800; }
    .fl-links { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
    .fl-link {
      display: inline-flex; align-items: center; justify-content: center; min-height: 36px; padding: 0 13px;
      border-radius: 999px; border: 1.5px solid var(--line); background: #FFFDFB; color: var(--ink);
      font-size: 11.5px; font-weight: 800; text-decoration: none; white-space: nowrap;
    }
    .fl-link.detail { border-color: var(--pink); background: var(--pink-soft); color: var(--accent-strong); }
    .fl-link.ticket { border-color: var(--mint); background: var(--mint-soft); color: var(--mint-strong); }
    .fl-link.share { border-style: dashed; color: var(--muted); }
    .fl-empty { text-align: center; font-size: 13px; font-weight: 800; color: var(--muted); padding: 18px 0; }
    .fl-note { margin: 4px 0 12px; padding: 10px 12px; border-radius: 14px; background: #fff; border: 1px solid var(--line); }
    .fl-note p { margin: 0 0 4px; font-size: 11.5px; color: var(--muted); line-height: 1.55; }
    .fl-note p:last-child { margin-bottom: 0; }
    @media (max-width: 699.98px) {
      .fl-row { gap: 4px; }
      .fl-row-label { min-width: 30px; height: 22px; margin-top: 11px; padding: 0 4px; font-size: 10.5px; letter-spacing: 0; }
      .fl-regions { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 4px; }
      .fl-kinds { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 4px; }
      .fl-chip { padding: 0 4px; font-size: 10.5px; letter-spacing: 0; }
      /* 2026-12-29: JA 390px 에서 '公演詳細 · チケット·公式情報 · 共有リンク' 3버튼이 1줄에 들어가게 간격만 조정 */
      .fl-links { gap: 4px; }
      .fl-link { padding: 0 8px; }
    }
    @media (max-width: 420px) {
      .fl-title { font-size: 15px; }
      .fl-head { gap: 4px; }
      .fl-badge { padding: 2px 7px; font-size: 10px; }
      .fl-date { font-size: 11.5px; }
      .fl-dday { font-size: 10px; padding: 1px 6px; }
      .fl-region-tag { padding: 1px 6px; font-size: 10px; }
      .fl-link { padding: 0 6px; }
    }
    @media (max-width: 389.98px) {
      .fl-chip { font-size: 10px; padding: 0 3px; }
      .fl-head { gap: 3px; }
      .fl-badge { padding: 2px 6px; font-size: 9.5px; }
      .fl-date { font-size: 11px; }
      .fl-dday { font-size: 9.5px; padding: 1px 5px; }
      .fl-region-tag { padding: 1px 5px; font-size: 9.5px; }
    }
    .hero-board { min-height: 36px; height: 36px; }
    .btn-prompt.secondary { min-height: 44px; }
    .lang-btn { min-height: 34px; min-width: 38px; }
    .footer-legal a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 6px; }
    html[data-lang="ja"] .fl-chip, html[data-lang="ja"] .fl-badge, html[data-lang="ja"] .fl-cond,
    html[data-lang="ja"] .fl-link { font-family: var(--font-display); font-weight: 700; }
""".strip()


_FOOTER_LINKS = (
    ("idol-stay.html", "🎤 공연 일정·숙소", "🎤 公演日程・宿泊"),
    ("ranking.html", "🏆 랭킹", "🏆 ランキング"),
    ("rookies.html", "🌟 이달의 신인", "🌟 今月の新人"),
    ("news.html", "📰 뉴스", "📰 ニュース"),
    ("anniversary.html", "🎉 기념일", "🎉 記念日"),
    ("top.html", "🔥 주목 공연 TOP 10", "🔥 注目公演TOP10"),
    ("venues.html", "🏟️ 회장 가이드", "🏟️ 会場ガイド"),
    ("planner.html", "🗓️ 내 원정 플래너", "🗓️ 参戦予定プランナー"),
    ("board.html", "🎟️ 게시판", "🎟️ 掲示板"),
    ("shop.html", "🛍 굿즈·체키 주문", "🛍 グッズ・チェキ注文"),
    ("groupbuy.html", "🎂 공동구매", "🎂 共同購入"),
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


def _hero_meta_html(current: str = PAGE_FILE) -> str:
    # 전 페이지 공통 상단 탭 순서 — test_oshiste_nav_order.py ORDER 와 같아야 한다.
    return rookies._hero_meta_html(current=current)


def _head_html(jsonld_script: str) -> str:
    page_url = BASE_URL + PAGE_FILE
    hreflang = (
        '  <link rel="alternate" hreflang="ko" href="%sfree-live.html">\n'
        '  <link rel="alternate" hreflang="x-default" href="%sfree-live.html">\n'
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
        '  <!-- OSHISTE_FREE_LIVE_JSONLD_START -->\n'
        '  %s\n'
        '  <!-- OSHISTE_FREE_LIVE_JSONLD_END -->\n'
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
        jsonld_script, GSC_TOKEN, GA_ID, GA_ID, _FL_STYLE,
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
        "name": TITLE_KO, "description": DESC_KO, "inLanguage": ["ko", "ja"],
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
    for i, ev in enumerate(events[:20], 1):
        shim = {
            "start": ev.get("start"), "end": ev.get("end"), "t0": ev.get("t0"), "t1": ev.get("t1"),
            "artistKo": ev.get("titleKo"), "tourKo": "", "venueKo": ev.get("venueKo"),
            "detailUrl": ev.get("detailUrl"), "ticketUrl": ev.get("ticketUrl"),
            "priceJpy": ev.get("priceJpy"), "organizerUrl": ev.get("organizerUrl"),
            "organizerName": ev.get("organizerName"), "map": ev.get("map"),
        }
        node = landing.build_music_event(shim)
        node["@id"] = page_url + "#event-" + str(ev.get("id") or i)
        # 무료 라이브 페이지의 핵심은 '무료 입장' — 오퍼 가격이 있으면 0 엔으로 명시(확인된 사실).
        if ev.get("kind") == "complete":
            node["offers"] = {
                "@type": "Offer", "price": 0, "priceCurrency": "JPY",
                "availability": "https://schema.org/InStock", "url": ev.get("ticketUrl") or ev.get("detailUrl") or page_url,
            }
        elements.append({"@type": "ListItem", "position": i, "item": node})
    item_list = {
        "@type": "ItemList", "@id": page_url + "#events", "name": H1_KO,
        "numberOfItems": len(elements), "itemListOrder": "https://schema.org/ItemListOrderAscending",
        "itemListElement": elements,
    }
    return _jsonld_script({"@context": "https://schema.org", "@graph": [website, webpage, crumb, item_list]})


def _cond_labels(ev: dict):
    """조건 배지 목록 [(ko, ja)] — first_n 은 '선착 N명 한정 / 先着N名限定' 으로 숫자를 살린다."""
    out = []
    title_ja = ev.get("titleJa") or ""
    for key in ev.get("conditions") or []:
        if key == "first_n":
            m = re.search(r"先着\s*(\d+)\s*名", title_ja) or re.search(r"先着\s*(\d+)\s*名", ev.get("feeNoteJa") or "")
            if m:
                out.append(("선착 %s명 한정" % m.group(1), "先着%s名限定" % m.group(1)))
                continue
        ko, ja = CONDITION_LABELS.get(key, ("조건부 ¥0", "条件付き¥0"))
        out.append((ko, ja))
    return out


def render_card(ev: dict, today: datetime.date) -> str:
    kind = ev.get("kind") or "conditional"
    k_ko, k_ja = KIND_LABELS.get(kind, ("조건부 ¥0", "条件付き¥0"))
    r_ko, r_ja = REGION_LABELS.get(ev.get("regionGroup") or "other", ("기타", "その他"))
    dday = _dday_label(ev.get("start") or "", today)

    parts = []
    parts.append('<article class="fl-card" data-fl-card data-id="%s" data-kind="%s" data-region-group="%s" data-conditions="%s">'
                 % (esc(ev.get("id")), esc(kind), esc(ev.get("regionGroup")), esc(",".join(ev.get("conditions") or []))))
    # ── 헤드 줄: 날짜 · D-day · 유형 배지 · +1D 배지 · 지역
    parts.append('<div class="fl-head">')
    parts.append('<span class="fl-date" data-ko="%s" data-ja="%s">%s</span>' % (
        esc(landing.short_date_ko(ev["start"])), esc(landing.short_date_ja(ev["start"])), esc(landing.short_date_ko(ev["start"]))))
    if dday:
        parts.append('<span class="fl-dday">%s</span>' % esc(dday))
    parts.append('<span class="fl-badge %s" %s>%s</span>' % (esc(kind), pa(k_ko, k_ja), esc(k_ko)))
    if ev.get("plus1d"):
        if ev.get("drinkYen"):
            d_ko = "+1D 별도 ¥%s" % "{:,}".format(int(ev["drinkYen"]))
            d_ja = "+1D 別途 ¥%s" % "{:,}".format(int(ev["drinkYen"]))
        else:
            d_ko, d_ja = "+1D 별도", "+1D 別途"
        parts.append('<span class="fl-badge oned" %s>%s</span>' % (pa(d_ko, d_ja), esc(d_ko)))
    parts.append('<span class="fl-region-tag" %s>%s</span>' % (pa(r_ko, r_ja), esc(r_ko)))
    parts.append('</div>')

    # ── 제목 — 끝 `!`/`!!` 가 한 글자만 다음 줄로 떨어지지 않게 표시용으로 붙여 준다
    raw_ko = ev.get("titleKo") or ev.get("titleJa") or ""
    raw_ja = ev.get("titleJa") or ev.get("titleKo") or ""
    title_ko = landing.protect_title(raw_ko)
    title_ja = landing.protect_title(raw_ja)
    title_ko_html = landing.protect_title_html(raw_ko)
    title_ja_html = landing.protect_title_html(raw_ja)
    parts.append('<h3 class="fl-title" data-ko="%s" data-ja="%s" data-ko-html="%s" data-ja-html="%s">%s</h3>' % (
        esc(title_ko), esc(title_ja), esc(title_ko_html), esc(title_ja_html), title_ko_html))

    # ── 회장 · 시간
    meta = []
    venue_ko = ev.get("venueKo") or ev.get("venueJa") or ""
    venue_ja = ev.get("venueJa") or ev.get("venueKo") or ""
    if venue_ko or venue_ja:
        meta.append('<span class="fl-venue" data-ko="%s" data-ja="%s">%s</span>' % (
            esc(venue_ko), esc(venue_ja), esc(venue_ko)))
    time_ko = ev.get("timeKo") or ev.get("timeJa") or ""
    time_ja = ev.get("timeJa") or ev.get("timeKo") or ""
    if time_ko or time_ja:
        meta.append('<span class="fl-time" data-ko="%s" data-ja="%s">%s</span>' % (
            esc(time_ko), esc(time_ja), esc(time_ko)))
    if meta:
        parts.append('<p class="fl-meta">%s</p>' % "".join(meta))

    # ── 조건 배지 (조건부 ¥0 때만)
    conds = _cond_labels(ev)
    if conds:
        badges = "".join('<span class="fl-cond" %s>%s</span>' % (pa(c_ko, c_ja), esc(c_ko)) for c_ko, c_ja in conds)
        parts.append('<div class="fl-conds" data-aria-ko="%s" data-aria-ja="%s" aria-label="%s">%s</div>' % (
            esc("조건: " + ", ".join(c_ko for c_ko, _ in conds)),
            esc("条件: " + "、".join(c_ja for _, c_ja in conds)),
            esc("조건: " + ", ".join(c_ko for c_ko, _ in conds)), badges))

    # ── 요금 안내
    fee_ko = (ev.get("feeNoteKo") or "").strip()
    fee_ja = (ev.get("feeNoteJa") or "").strip()
    if fee_ja or fee_ko:
        parts.append('<p class="fl-fee"><b %s>요금</b> <span data-ko="%s" data-ja="%s">%s</span></p>' % (
            pa("요금", "料金"), esc(fee_ko or fee_ja), esc(fee_ja or fee_ko), esc(fee_ko or fee_ja)))

    # ── 링크: 상세(공연 카드 딥링크) · 티켓/공식 · 공유 딥링크
    links = []
    links.append('<a class="fl-link detail" data-fl-detail="%s" href="idol-stay.html?event=%s" %s>%s</a>' % (
        esc(ev.get("id")), esc(ev.get("id")), pa("공연 상세", "公演詳細"), esc("공연 상세")))
    ext = ev.get("ticketUrl") or ev.get("detailUrl")
    if ext:
        links.append('<a class="fl-link ticket" href="%s" target="_blank" rel="noopener noreferrer" %s>%s</a>' % (
            esc(ext), pa("🎫 티켓·공식 정보 ↗", "🎫 チケット・公式情報 ↗"), esc("🎫 티켓·공식 정보 ↗")))
    links.append('<a class="fl-link share" data-fl-share="%s" href="free-live.html?event=%s" %s>%s</a>' % (
        esc(ev.get("id")), esc(ev.get("id")), pa("🔗 공유 링크", "🔗 共有リンク"), esc("🔗 공유 링크")))
    parts.append('<div class="fl-links">%s</div>' % "".join(links))
    parts.append('</article>')
    return "".join(parts)


_INLINE_JS = r"""<script>
(function () {
  "use strict";
  var state = { region: "all", kind: "all" };
  var cards = Array.prototype.slice.call(document.querySelectorAll("[data-fl-card]"));
  var regionChips = Array.prototype.slice.call(document.querySelectorAll("[data-fl-region-chip]"));
  var kindChips = Array.prototype.slice.call(document.querySelectorAll("[data-fl-kind-chip]"));
  var stats = Array.prototype.slice.call(document.querySelectorAll("[data-fl-stat]"));
  var result = document.getElementById("fl-result");
  var secCount = document.getElementById("fl-sec-count");
  var empty = document.getElementById("fl-empty");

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
  function regionLabel(lang) {
    if (state.region === "all") return lang === "ja" ? "すべて" : "전체";
    for (var i = 0; i < regionChips.length; i++) {
      if (regionChips[i].getAttribute("data-fl-region-chip") === state.region) {
        var v = regionChips[i].getAttribute(lang === "ja" ? "data-fl-chip-label-ja" : "data-fl-chip-label-ko");
        if (v) return v;
      }
    }
    return state.region;
  }
  function countCards(attr, key, scope) {
    var n = 0;
    cards.forEach(function (card) {
      if (key !== "all" && card.getAttribute(attr) !== key) return;
      if (scope && !scope(card)) return;
      n += 1;
    });
    return n;
  }
  function inRegion(card) {
    return state.region === "all" || card.getAttribute("data-region-group") === state.region;
  }
  function inKind(card) {
    return state.kind === "all" || card.getAttribute("data-kind") === state.kind;
  }
  function paintChip(btn, n) {
    var lko = btn.getAttribute("data-fl-chip-label-ko");
    var lja = btn.getAttribute("data-fl-chip-label-ja");
    if (lko === null || lja === null) return;
    setPair(btn, lko + " " + n + "건", lja + " " + n + "件");
    btn.classList.toggle("zero", n === 0);
  }
  function updateStats() {
    stats.forEach(function (el) {
      var key = el.getAttribute("data-fl-stat") || "all";
      el.textContent = String(countCards("data-kind", key, inRegion));
    });
  }
  function updateChips() {
    regionChips.forEach(function (btn) {
      paintChip(btn, countCards("data-region-group", btn.getAttribute("data-fl-region-chip") || "all", inKind));
    });
    kindChips.forEach(function (btn) {
      paintChip(btn, countCards("data-kind", btn.getAttribute("data-fl-kind-chip") || "all", inRegion));
    });
  }
  function updateResult(shown) {
    var scope = countCards("data-kind", "all", inRegion);
    if (result) {
      var ko = state.region === "all"
        ? ("전체 " + scope + "건 중 " + shown + "건 표시")
        : (regionLabel("ko") + " " + scope + "건 중 " + shown + "건 표시");
      var ja = state.region === "all"
        ? ("全" + scope + "件中 " + shown + "件表示")
        : (regionLabel("ja") + " " + scope + "件中 " + shown + "件表示");
      setPair(result, ko, ja);
    }
    if (secCount) setPair(secCount, shown + "건", shown + "件");
  }
  function apply() {
    var shown = 0;
    cards.forEach(function (card) {
      var show = inRegion(card) && inKind(card);
      card.hidden = !show;
      if (show) shown += 1;
    });
    regionChips.forEach(function (t) {
      var on = t.getAttribute("data-fl-region-chip") === state.region;
      t.classList.toggle("on", on);
      t.setAttribute("aria-pressed", on ? "true" : "false");
    });
    kindChips.forEach(function (t) {
      var on = t.getAttribute("data-fl-kind-chip") === state.kind;
      t.classList.toggle("on", on);
      t.setAttribute("aria-pressed", on ? "true" : "false");
    });
    if (empty) empty.hidden = shown > 0;
    updateResult(shown);
    updateChips();
    updateStats();
  }
  function refresh() { apply(); }
  regionChips.forEach(function (t) {
    t.addEventListener("click", function () {
      state.region = t.getAttribute("data-fl-region-chip") || "all";
      apply();
    });
  });
  kindChips.forEach(function (t) {
    t.addEventListener("click", function () {
      state.kind = t.getAttribute("data-fl-kind-chip") || "all";
      apply();
    });
  });
  // KO/JA 토글 뒤 건수·안내 문구를 현재 언어로 다시 맞춘다.
  var lt = document.getElementById("lang-toggle");
  if (lt) {
    lt.addEventListener("click", function () {
      refresh();
      if (typeof window !== "undefined" && window.setTimeout) window.setTimeout(refresh, 0);
    });
  }
  // 공유·상세 딥링크는 현재 언어를 보존한다 — JA: free-live.html?event=<id>&lang=ja / idol-stay-ja.html?event=<id>
  function syncLinkHrefs() {
    var ja = currentLang() === "ja";
    document.querySelectorAll("[data-fl-share]").forEach(function (a) {
      var id = a.getAttribute("data-fl-share");
      a.setAttribute("href", "free-live.html?event=" + encodeURIComponent(id) + (ja ? "&lang=ja" : ""));
    });
    document.querySelectorAll("[data-fl-detail]").forEach(function (a) {
      var id = a.getAttribute("data-fl-detail");
      a.setAttribute("href", (ja ? "idol-stay-ja.html" : "idol-stay.html") + "?event=" + encodeURIComponent(id));
    });
  }
  function queryParam(name) {
    try {
      var raw = (window.location.search || "").replace(/^\?/, "");
      if (!raw) return "";
      var parts = raw.split("&");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split("=");
        if (decodeURIComponent(kv[0] || "") === name) return decodeURIComponent((kv[1] || "").replace(/\+/g, " "));
      }
    } catch (e) {}
    return "";
  }
  // ?event=<id> 공유 딥링크 — 해당 카드만 보이도록 필터를 초기화하고 강조·스크롤.
  function focusEvent(id) {
    if (!id) return;
    var target = null;
    cards.forEach(function (card) {
      if (card.getAttribute("data-id") === id) target = card;
    });
    if (!target) return;
    state.region = "all";
    state.kind = "all";
    apply();
    target.classList.add("fl-focus");
    if (target.scrollIntoView) {
      window.setTimeout(function () {
        try { target.scrollIntoView({ behavior: "smooth", block: "center" }); } catch (e) { target.scrollIntoView(); }
      }, 60);
    }
  }
  syncLinkHrefs();
  apply();
  focusEvent(queryParam("event"));
  var lt2 = document.getElementById("lang-toggle");
  if (lt2) lt2.addEventListener("click", function () { window.setTimeout(syncLinkHrefs, 0); });
  // landing.js(lang-detect) 가 페이지 로드 뒤에 언어를 정하므로, html 의 data-lang 이 바뀔 때마다 다시 맞춘다.
  function refreshAll() { syncLinkHrefs(); refresh(); }
  if (typeof MutationObserver !== "undefined") {
    new MutationObserver(refreshAll).observe(document.documentElement, { attributes: true, attributeFilter: ["data-lang", "lang"] });
  }
  window.addEventListener("load", refreshAll);
  document.addEventListener("DOMContentLoaded", function () { window.setTimeout(refreshAll, 0); });
})();
</script>"""


def render_html(doc: dict, today: datetime.date) -> str:
    events = doc.get("events") or []
    counts = doc.get("counts") or {}
    total = counts.get("total", len(events))
    complete = counts.get("complete", 0)
    conditional = counts.get("conditional", 0)
    by_region = counts.get("byRegion") or {}
    sub_ko = "무료로 볼 수 있는 아이돌 라이브 공연 %d건 · %s 기준 · 완전 무료 %d건 / 조건부 ¥0 %d건" % (
        total, landing.fmt_date_ko(today.isoformat()), complete, conditional)
    sub_ja = "無料で観られるアイドルライブ公演%d件・%s時点・完全無料%d件 / 条件付き¥0 %d件" % (
        total, landing.fmt_date_ja(today.isoformat()), complete, conditional)

    stats = (
        ("all", "전체", "すべて", total),
        ("complete", "완전 무료", "完全無料", complete),
        ("conditional", "조건부 ¥0", "条件付き¥0", conditional),
    )
    stat_cards = "".join(
        '<div class="stat-card"><span class="stat-k" %s>%s</span>'
        '<span class="stat-v" data-fl-stat="%s">%d</span><span class="stat-u" %s>%s</span></div>'
        % (pa(k_ko, k_ja), esc(k_ko), key, val, pa("건", "件"), esc("건"))
        for key, k_ko, k_ja, val in stats
    )
    stat_row = ('<section class="stat-row fl-stats" data-aria-ko="건수" data-aria-ja="件数" '
                'aria-label="건수">%s</section>' % stat_cards)

    def _chip_btn(cls, attr, value, label_ko, label_ja, count, pressed):
        text_ko = "%s %d건" % (label_ko, count)
        text_ja = "%s %d件" % (label_ja, count)
        return ('<button class="%s%s" type="button" %s="%s" aria-pressed="%s" '
                'data-fl-chip-label-ko="%s" data-fl-chip-label-ja="%s" %s>%s</button>') % (
            cls, " zero" if count == 0 else "", attr, esc(value), "true" if pressed else "false",
            esc(label_ko), esc(label_ja), pa(text_ko, text_ja), esc(text_ko))

    region_chips = [_chip_btn("fl-chip fl-region-chip", "data-fl-region-chip", "all", "전체", "すべて", total, True)]
    for key, ko_lbl, ja_lbl in REGION_GROUPS:
        region_chips.append(_chip_btn("fl-chip fl-region-chip", "data-fl-region-chip", key, ko_lbl, ja_lbl,
                                      by_region.get(key, 0), False))
    kind_chips = [
        _chip_btn("fl-chip fl-kind-chip", "data-fl-kind-chip", "all", "전체", "すべて", total, True),
        _chip_btn("fl-chip fl-kind-chip", "data-fl-kind-chip", "complete", "완전 무료", "完全無料", complete, False),
        _chip_btn("fl-chip fl-kind-chip", "data-fl-kind-chip", "conditional", "조건부 ¥0", "条件付き¥0", conditional, False),
    ]
    controls = (
        '<section class="fl-controls" data-aria-ko="지역·유형 필터" data-aria-ja="地域・タイプフィルター" '
        'aria-label="지역·유형 필터">'
        '<div class="fl-row"><span class="fl-row-label" aria-hidden="true" %s>지역</span>'
        '<div class="fl-regions" role="group" %s aria-label="지역 선택">%s</div></div>'
        '<div class="fl-row"><span class="fl-row-label" aria-hidden="true" %s>유형</span>'
        '<div class="fl-kinds" role="group" %s aria-label="유형 선택">%s</div></div>'
        '</section>' % (
            pa("지역", "地域"), paa("지역 선택", "地域を選択"), "".join(region_chips),
            pa("유형", "タイプ"), paa("유형 선택", "タイプを選択"), "".join(kind_chips),
        )
    )
    result_ko = "전체 %d건 중 %d건 표시" % (total, total)
    result_ja = "全%d件中 %d件表示" % (total, total)
    result_line = '<p class="fl-result" id="fl-result" aria-live="polite" %s>%s</p>' % (
        pa(result_ko, result_ja), esc(result_ko))

    cards = "".join(render_card(ev, today) for ev in events)
    empty_hidden = " hidden" if events else ""
    empty = ('<p class="fl-empty" id="fl-empty"%s %s>조건에 맞는 무료 라이브가 없어요.</p>'
             % (empty_hidden, pa("조건에 맞는 무료 라이브가 없어요.", "条件に合う無料ライブがありません。")))

    sec_head = (
        '<div class="sec-head"><h2 class="sec-title" id="h-free" %s>무료로 볼 수 있는 라이브 공연</h2>'
        '<span class="sec-count" id="fl-sec-count" %s>%s</span></div>'
        '<p class="sec-sub" %s>제목과 요금 안내에 무료·¥0 근거가 있는 공연만 날짜순으로 모았어요. '
        '요금·조건은 공식 안내에서 확인해 주세요.</p>'
    ) % (
        pa("무료로 볼 수 있는 라이브 공연", "無料で観られるライブ公演"),
        pa("%d건" % total, "%d件" % total), esc("%d건" % total),
        pa("제목과 요금 안내에 무료·¥0 근거가 있는 공연만 날짜순으로 모았어요. 요금·조건은 공식 안내에서 확인해 주세요.",
           "タイトルや料金案内に無料・¥0の根拠がある公演だけを日付順にまとめました。料金・条件は公式案内でご確認ください。"),
    )

    notes = (
        '<section class="fl-note">'
        '<p %s>완전 무료 = 일반 관람객 누구나 무료 입장(무전 라이브·관람 무료·프리 라이브·일반 ¥0 등). '
        '조건부 ¥0 = 여성·신규·학생·생일·후방석 한정·선착 한정 등 조건을 만족할 때만 ¥0.</p>'
        '<p %s>+1D 별도 = 1드링크(음료) 대금이 입장료와 따로 필요한 경우예요. 금액을 확인할 수 있으면 함께 표시해요.</p>'
        '<p %s>유료 공연의 부가 안내(초·중학생 이하 무료, 드링크 무료, 재입장 무료 등)만 있는 건은 빼고 분류했어요. '
        '끝난 공연은 자동으로 빠지고, 매 동기화마다 다시 분류해요.</p>'
        '</section>'
    ) % (
        pa("완전 무료 = 일반 관람객 누구나 무료 입장(무전 라이브·관람 무료·프리 라이브·일반 ¥0 등). "
           "조건부 ¥0 = 여성·신규·학생·생일·후방석 한정·선착 한정 등 조건을 만족할 때만 ¥0.",
           "完全無料＝一般の観客なら誰でも無料で入場できる公演（無銭ライブ・観覧無料・フリーライブ・一般¥0など）。"
           "条件付き¥0＝女性・新規・学生・誕生日・後方席限定・先着限定などの条件を満たす場合のみ¥0。"),
        pa("+1D 별도 = 1드링크(음료) 대금이 입장료와 따로 필요한 경우예요. 금액을 확인할 수 있으면 함께 표시해요.",
           "+1D別途＝1ドリンク代が入場料とは別に必要な場合です。金額が確認できるときは金額も併記します。"),
        pa("유료 공연의 부가 안내(초·중학생 이하 무료, 드링크 무료, 재입장 무료 등)만 있는 건은 빼고 분류했어요. "
           "끝난 공연은 자동으로 빠지고, 매 동기화마다 다시 분류해요.",
           "有料公演の追加案内（小・中学生以下無料、ドリンク無料、再入場無料など）だけの公演は除外して分類しています。"
           "終了した公演は自動で除外し、同期のたびに分類し直します。"),
    )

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
        '  ' + stat_row,
        '  ' + controls,
        '  ' + result_line,
        '  <main>',
        '    <section class="day-sec" id="free-lives" aria-labelledby="h-free">',
        '      ' + sec_head,
        '      <div class="fl-list" id="fl-list">' + cards + '</div>',
        '      ' + empty,
        '    </section>',
        '    ' + notes,
        '  </main>',
        '  ' + _footer_html(),
        '  <p class="note" %s>기준일: %s · 요금·조건·시간은 주최자 사정으로 바뀔 수 있으니 공식 페이지에서 확인해 주세요.</p>' % (
            pa("기준일: %s · 요금·조건·시간은 주최자 사정으로 바뀔 수 있으니 공식 페이지에서 확인해 주세요."
               % landing.fmt_date_ko(today.isoformat()),
               "基準日: %s・料金・条件・時間は主催者の都合で変わる場合があるので公式ページでご確認ください。"
               % landing.fmt_date_ja(today.isoformat())),
            esc(landing.fmt_date_ko(today.isoformat()))),
        '</div>',
        '<script src="assets/landing.js?v=20261226" defer></script>',
        _INLINE_JS,
        '</body>',
        '</html>',
        '',
    ]
    return head + "\n".join(body)


def render_ja_stub() -> str:
    """free-live-ja.html — X 카드용 일본어 OGP 진입 스텁(즉시 free-live.html?lang=ja 로 이동)."""
    stub_url = BASE_URL + JA_STUB_FILE
    desc_ja = DESC_JA
    jsonld = json.dumps({
        "@context": "https://schema.org", "@type": "WebPage",
        "@id": stub_url + "#webpage", "url": stub_url,
        "name": TITLE_JA, "description": desc_ja, "inLanguage": "ja",
        "isPartOf": {"@id": WEBSITE_ID},
    }, ensure_ascii=False, separators=(",", ":"))
    return ("""<!DOCTYPE html>
<html lang="ja" data-lang="ja">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#F2789B">
  <title>%(title)s</title>
  <meta name="description" content="%(desc)s">
  <link rel="canonical" href="%(canonical)s">
  <link rel="icon" type="image/png" href="assets/oshiste-mark.png">
  <link rel="manifest" href="manifest.webmanifest">
  <link rel="apple-touch-icon" sizes="180x180" href="assets/icons/apple-touch-icon.png">
  <meta property="og:type" content="website">
  <meta property="og:url" content="%(stub_url)s">
  <meta property="og:title" content="%(title)s">
  <meta property="og:description" content="%(desc)s">
  <meta property="og:image" content="https://oshiste.com/assets/og-image-ja.png">
  <meta property="og:image:width" content="1200">
  <meta property="og:image:height" content="630">
  <meta property="og:image:alt" content="%(og_alt)s">
  <meta property="og:site_name" content="%(site_name)s">
  <meta property="og:locale" content="ja_JP">
  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="%(title)s">
  <meta name="twitter:description" content="%(desc)s">
  <meta name="twitter:image" content="https://oshiste.com/assets/og-image-ja.png">
  <meta name="twitter:image:alt" content="%(og_alt)s">
  <script type="application/ld+json">%(jsonld)s</script>
  <link rel="stylesheet" href="assets/landing.css?v=20261230a">
  <script src="assets/lang-detect.js?v=20261226"></script>
  <script>
    (function () {
      // 日本語リンクから来た人は端末の言語に関係なく日本語で開始する。
      try { if (window.OshisteLang && window.OshisteLang.save) window.OshisteLang.save("ja"); } catch (e) {}
      try {
        var query = (window.location.search || "").replace(/^\\?/, "").split("&");
        var rest = [];
        for (var i = 0; i < query.length; i++) {
          if (!query[i] || query[i] === "lang" || query[i].indexOf("lang=") === 0) continue;
          rest.push(query[i]);
        }
        rest.push("lang=ja");
        if (window.location.hash) rest[rest.length - 1] += window.location.hash;
        window.location.replace("free-live.html?" + rest.join("&"));
      } catch (e) {}
    })();
  </script>
</head>
<body>
  <main class="wrap">
    <section class="hero">
      <h1>%(title)s</h1>
      <p>%(desc)s</p>
      <p><a href="free-live.html?lang=ja">無銭ライブの一覧を見る →</a></p>
      <p>自動で移動しない場合は上のリンクを押してください。</p>
    </section>
  </main>
</body>
</html>
""" % {
        "title": esc(TITLE_JA), "desc": esc(desc_ja), "canonical": BASE_URL + PAGE_FILE,
        "stub_url": stub_url, "og_alt": esc(JA_OG_ALT), "site_name": esc(JA_SITE_NAME),
        "jsonld": jsonld.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e"),
    })


# --------------------------------------------------------------------------- build


def build_all(planner_events, curated, auto_events, portal_events, today: datetime.date,
              now: datetime.datetime, base_dir: str = BASE):
    """data/idol_free_lives.json + free-live.html + free-live-ja.html 텍스트를 돌려준다(쓰기는 호출 측)."""
    raw_index = raw_price_index(curated, auto_events, portal_events)
    doc = collect(planner_events, raw_index, today, now=now)
    doc["generatedAt"] = now.isoformat(timespec="seconds")
    json_text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    html_text = render_html(doc, today)
    ja_text = render_ja_stub()
    return {JSON_REL.replace(os.sep, "/"): json_text, PAGE_FILE: html_text, JA_STUB_FILE: ja_text}


def _load_json(path: str):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv=None) -> int:
    """체크인된 planner·원본 JSON 으로 free-live 세 파일만 다시 만든다."""
    argv = list(sys.argv[1:] if argv is None else argv)
    now = datetime.datetime.now(JST)
    today = now.date()
    for arg in argv:
        if arg.startswith("--today="):
            today = datetime.date.fromisoformat(arg.split("=", 1)[1])
    planner = _load_json(PLANNER_PATH)
    curated, auto_events, portal_events = [], [], []
    for path in RAW_SOURCE_FILES:
        try:
            doc = _load_json(path)
        except (OSError, ValueError):
            continue
        evs = doc.get("events") if isinstance(doc, dict) else doc
        if not isinstance(evs, list):
            continue
        if path.endswith("idol_events.json"):
            curated = evs
        elif path.endswith("idol_events_auto.json"):
            auto_events = evs
        else:
            portal_events = evs
    docs = build_all(planner.get("events") or [], curated, auto_events, portal_events, today, now)
    for rel, text in docs.items():
        path = os.path.join(BASE, rel)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    doc = json.loads(docs[JSON_REL])
    c = doc["counts"]
    print("FREE_LIVE total=%d complete=%d conditional=%d excluded=%d regions=%s" % (
        c["total"], c["complete"], c["conditional"], c["excluded"], c["byRegion"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
