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
import time
import unicodedata
import urllib.request

JST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; oshiste-sync/1.0; +https://oshiste.com/)"
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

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
    if _NOT_IDOL.search(t) or _GOODS_ONLY.search(t):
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
                "lineup": performers[:30],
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


def fetch_ticketdive_detail(url: str, timeout: int = 20) -> dict:
    """TicketDive 이벤트 상세(__NEXT_DATA__) → 확정된 판매 개시일 등."""
    text = http_get(url, timeout=timeout)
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
    for ti in infos:
        if not isinstance(ti, dict):
            continue
        if str(ti.get("receptionType") or "") != "first":
            continue
        sa = str(ti.get("startApply") or "")
        if sa:
            try:
                dt = datetime.datetime.fromisoformat(sa.replace("Z", "+00:00")).astimezone(JST)
                first_starts.append(dt.date().isoformat())
            except Exception:  # noqa: BLE001
                pass
    stages = []
    for st in (ed.get("stages") or []):
        if not isinstance(st, dict):
            continue
        stages.append({
            "name": str(st.get("stageName") or ""),
            "open": str(st.get("openVenue") or ""),
            "start": str(st.get("startStage") or ""),
            "venue": _clean(str((st.get("venue") or {}).get("name") or "")),
        })
    return {
        "saleStart": min(first_starts) if first_starts else "",
        "stages": stages,
        "name": _clean(str((ed.get("event") or {}).get("name") or "")),
    }


def apply_ticketdive_enrichment(events: list, today: datetime.date, now: datetime.datetime,
                                cache_path: str, budget: int = 10, ttl_hours: float = 24.0,
                                days: int = 30) -> tuple:
    """TicketDive 링크가 있는 이벤트에 확정된 판매 개시일(ticketSaleStart)을 보강한다.

    - 상세 페이지 JSON의 일반 선착 판매(receptionType=first) startApply(일본 시간 날짜)만 사용.
    - lottery(추첨) 시작일은 일반 판매 개시일이 아니므로 쓰지 않는다.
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
    out = {"enriched": 0, "fetched": 0, "failed": 0, "cached": 0, "budget_left": budget}
    last = today + datetime.timedelta(days=days)
    candidates = []
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "")
        if not start or start < today.isoformat() or start > last.isoformat():
            continue
        if ev.get("ticketSaleStart"):
            continue
        url = _ticketdive_url(ev)
        if not url:
            continue
        candidates.append((ev, url))
    for ev, url in candidates:
        ent = entries.get(url)
        fresh = False
        if isinstance(ent, dict) and ent.get("fetchedAt"):
            try:
                at = datetime.datetime.fromisoformat(ent["fetchedAt"])
                if at.tzinfo is None:
                    at = at.replace(tzinfo=JST)
                fresh = (now - at).total_seconds() < ttl_hours * 3600
            except Exception:  # noqa: BLE001
                fresh = False
        if not fresh and out["fetched"] < budget:
            out["fetched"] += 1
            try:
                info = fetch_ticketdive_detail(url, timeout=15)
                ent = {"fetchedAt": now.isoformat(timespec="seconds"),
                       "saleStart": info.get("saleStart") or ""}
                entries[url] = ent
                time.sleep(0.6)
            except Exception:  # noqa: BLE001
                out["failed"] += 1
                continue
        if isinstance(ent, dict) and ent.get("saleStart") and re.match(r"^\d{4}-\d{2}-\d{2}", ent["saleStart"]):
            ev["ticketSaleStart"] = ent["saleStart"][:10]
            out["enriched"] += 1
            out["cached" if fresh else "fetched"] += 0
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    return out, text


def _ticketdive_url(ev: dict) -> str:
    urls = []
    for l in (ev.get("ticketLinks") or []):
        if isinstance(l, dict) and l.get("url"):
            urls.append(str(l["url"]))
    for k in ("ticketUrl", "ticketURL"):
        if ev.get(k):
            urls.append(str(ev[k]))
    for u in urls:
        if "ticketdive.com/event/" in u:
            return u.split("#")[0].split("?")[0]
        if "t-dv.com/" in u:
            return u
    return ""


# --------------------------------------------------------------------------- TIGET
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
            if place and place not in ("大阪府", "兵庫県"):
                continue
            region = "kobe" if place == "兵庫県" else ("osaka" if place == "大阪府" else classify_region_local(title + " " + perf))
            if regions and region not in regions:
                continue
            out.append({
                "source": "tiget",
                "date": _iso(d),
                "detailUrl": "https://tiget.net/events/%s" % eid,
                "title": title,
                "venue": "",
                "venuePrefecture": place,
                "lineup": [x.strip() for x in perf.split(" / ") if x.strip()][:30],
                "region": region,
                "long": True,
                "tigetId": eid,
            })
        except Exception:  # noqa: BLE001
            continue
    return out


def parse_tiget_detail(text: str) -> dict:
    """TIGET 이벤트 상세: JSON-LD Event(회장·시작시각) + 'HH:MM開場 / HH:MM開演'."""
    out = {}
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
    return out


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
                        "lineup": lineup[:30], "region": "osaka", "long": True, "_text": _clean(blk)})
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
                        "lineup": lineup[:30], "region": region, "long": True, "_text": title + " " + " / ".join(lineup) + " " + ptxt})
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
_REGION_RULES = (
    ("kobe", re.compile(r"神戸|三宮|元町|灘区|六甲|ポートアイランド|芦屋|西宮|尼崎")),
    ("osaka", re.compile(r"大阪|梅田|心斎橋|難波|なんば|アメ村|アメリカ村|堺|天王寺|本町|中崎|江坂|北堀江|京セラ|枚方|東大阪|阿倍野|西九条|弁天町|福島|十三|淡路|大正|南堀江|日本橋|恵美須|動物園前|天下茶屋|吹田|豊中|谷町|長堀|四ツ橋|淀屋橋|天満|扇町|ドーム前|守口|門真|八尾|高槻|茨木|寝屋川|交野|堺筋|OSAKA|Namba|Bayside|SUNHALL|amHALL|Panhead|CLAPPER|SHOVEL|VARON|Zeela|BANGBOO|SOMALI|CONPASS|ODYSSEY")),
    ("tokyo", re.compile(r"東京|渋谷|新宿|池袋|下北沢|秋葉原|上野|品川|代官山|中野|高円寺|吉祥寺|横浜|川崎|幕張")),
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
LP_PREFS = (("大阪府", "osaka"), ("兵庫県", "kobe"), ("京都府", "other"))
LP_PAGE_SIZE = 20
LP_MAX_PAGES = 12
LP_DETAIL_BUDGET = 60
LP_CACHE_REL = os.path.join("data", "idol_livepocket_cache.json")
_LP_PREF_REGION = {"大阪府": "osaka", "兵庫県": "kobe", "京都府": "other"}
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
    if _LP_LIVE_KW.search(title):
        return True
    if _LP_SOFT_NOISE.search(title):
        return False
    lineup = rec.get("lineup") or []
    if _team_norm_hit(lineup, matcher):
        return True
    text = title + " " + " ".join(str(x) for x in lineup)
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
            pm = re.search(r"[（(](大阪府|京都府|兵庫県)[）)]\s*$", vtxt)
            if pm:
                pref = pm.group(1)
                vtxt = vtxt[:pm.start()].strip()
            cm = re.search(r'<span class="event-card__cast">出演者</span>(.*?)</p>', blk, re.S)
            lineup = [x.strip() for x in _clean(cm.group(1)).split(" / ") if x.strip()] if cm else []
            gmatch = re.search(r'event-card__tag">(.*?)</span>', blk, re.S)
            tag = _clean(gmatch.group(1)) if gmatch else ""
            out.append({"lpId": eid, "title": title, "date": d0, "endDate": d1,
                        "startTime": start_t, "venue": vtxt, "pref": pref,
                        "lineup": lineup[:30], "tag": tag})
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
        preg = _LP_PREF_REGION.get(c.get("pref") or "") or region or "other"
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
            out["performer"] = names[:30]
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
        rec["lineup"] = perf[:30]
    if ent.get("organizerName"):
        rec["organizerName"] = ent["organizerName"]
    if ent.get("organizerUrl"):
        rec["organizerUrl"] = ent["organizerUrl"]


def apply_livepocket_details(records: list, cache_path: str, now: datetime.datetime,
                             budget: int = LP_DETAIL_BUDGET, ttl_hours: float = 24.0) -> tuple:
    """LivePocket 레코드에 상세 JSON-LD(가격·판매원·회장·개장/개연 시간)를 보강한다.

    - 모든 LivePocket 레코드에 티켓 판매 페이지(livepocket.jp/e/...) ticketLinks 를 단다.
    - 상세는 24h TTL 캐시로 재사용하고, 회당 예산(budget)까지만 새로 요청한다.
    - JSON-LD 에 실제로 있는 값만 옮긴다(가격 없으면 price 비움, 매진/재고 표기도 넣지 않는다).
    """
    entries = _cache_load(cache_path)
    st = {"cached": 0, "fetched": 0, "failed": 0, "budget_left": budget}
    for rec in records or []:
        if not isinstance(rec, dict) or rec.get("source") != "livepocket":
            continue
        url = str(rec.get("detailUrl") or "")
        if not url:
            continue
        rec.setdefault("ticketLinks", [{"label": "LivePocket", "url": url}])
        ent = entries.get(url)
        if _cache_fresh(ent, now, ttl_hours):
            st["cached"] += 1
        elif st["fetched"] < budget:
            st["fetched"] += 1
            try:
                txt = http_get(url, timeout=20)
                ent = parse_livepocket_detail(txt)
                ent["fetchedAt"] = now.isoformat(timespec="seconds")
                entries[url] = ent
                time.sleep(0.5)
            except Exception:  # noqa: BLE001
                st["failed"] += 1
                continue
        if isinstance(ent, dict):
            _apply_livepocket_entry(rec, ent)
    st["budget_left"] = max(0, budget - st["fetched"])
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"), "entries": entries}
    return st, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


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
)
EVENTENTERNOTE_OSAKA_PREF = 27
EVENTENTERNOTE_HYOGO_PREF = 28
EN_PAGE_SIZE = 30
EN_PLACE_MAX_PAGES = 4
EN_MONTH_MAX_PAGES = 8
EN_WORD_MAX_PAGES = 4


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
                        "startTime": _hhmm(sm.group(1)) if sm else "", "lineup": actors[:30]})
        except Exception:  # noqa: BLE001
            continue
    return out


def is_eventernote_idol(rec: dict, matcher: dict) -> bool:
    """Eventernote 행이 아이돌 공연인지 — strict.

    출연진 이름(정규화 정확 일치)이 target_type=idol 팀 DB 와 같거나,
    아이돌 강한 키워드가 제목에 있을 때만. 밴드/메탈/토크/撮影会 등은 먼저 뺀다.
    """
    text = str(rec.get("title") or "") + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
    if _EN_NOISE.search(text):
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
    if _team_norm_hit(rec.get("lineup") or [], matcher, trusted_only=True):
        return True
    text = title + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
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
                        "lineup": lineup[:30], "region": region, "long": True,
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
    if _EN_NOISE.search(text):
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


# --------------------------------------------------------------------------- 수집 오케스트레이션
# TicketDive 검색은 q 하나에 공연 20건(날짜순)까지만 돌려준다. 지역 키워드만 쓰면 회장에 공연이 몰린
# 기간에는 먼 날짜 공연이 20건 밖으로 밀려 빠진다 — 2027-01-31 HABATAKE! IDOL!! Vol.32 @ BananaHall
# (梅田 검색 20건이 2027-01-08 에서 끝났다)이 그 예. 회장명으로 따로 물으면 그 회장 공연만 돌아와
# (대개 20건 미만) 창 끝까지 들어온다. 2026-12-26 실측으로 지역어 13개 검색 70건 →
# 회장명 포함 136건(오사카·고베 아이돌, 창 64일).
TD_KEYWORDS = ("梅田", "心斎橋", "なんば", "難波", "大阪", "堺", "アメリカ村", "京セラドーム", "新大阪", "江坂",
               "十三", "神戸", "北堀江")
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
                     "LIVE SQUARE 2nd LINE", "心斎橋ROCKTOWN", "アメリカ村BEYOND", "心斎橋CONPASS", "心斎橋PANHEAD")
TIGET_KEYWORDS = ("アイドル", "対バン", "生誕", "定期公演", "ワンマン", "アイドルフェス") + FANMEET_KEYWORDS

# TicketDive 검색만 따로 쓰는 짧은 TTL 캐시. 포털 전체 캐시(12시간)가 신선한 동안에도
# 판매 공개와 동시에 검색에 올라온 공연을 1시간 안에 잡는다.
# 2026-12-26 dcandy13: TicketDive 공개(release) 22:00 JST, 직전 포털 수집 19:10 → 12시간 캐시에 막혀 누락.
TD_SEARCH_CACHE_REL = os.path.join("data", "idol_ticketdive_search_cache.json")
TD_SEARCH_TTL_HOURS = 1.0


def collect_ticketdive(today: datetime.date, regions, long_horizon: int, team_names: set = None) -> tuple:
    """TicketDive 검색(SSR JSON) — 지역 키워드 + 회장명(변형 표기 포함) + 팬 접촉형. (records, stats)."""
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
    out = []
    if team_names is None:
        team_names = _load_team_names()
    import urllib.parse as _up
    for kw in TD_KEYWORDS + TD_VENUE_KEYWORDS + FANMEET_KEYWORDS:
        try:
            text = http_get("https://ticketdive.com/search?q=" + _up.quote(kw), timeout=20)
            got = parse_ticketdive_search(text, today, long_horizon, regions)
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
        except Exception as exc:  # noqa: BLE001
            st["pages_failed"] += 1
            st.setdefault("errors", []).append("%s %s" % (kw, type(exc).__name__))
        time.sleep(0.7)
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
        st = {"status": "cached", "pages_ok": 0, "pages_failed": 0, "records": len(recs),
              "kept": len(recs), "fetchedAt": (ent or {}).get("fetchedAt")}
        return recs, st, None
    recs, st = collect_ticketdive(today, regions, long_horizon, team_names)
    st["status"] = "collected"
    if st.get("pages_ok", 0) <= 0 and isinstance(ent, dict) and ent.get("records"):
        prev = _usable(ent.get("records"))
        st["status"] = "failed_keep_previous"
        return prev, st, None
    doc = {"schema": 1, "updatedAt": now.isoformat(timespec="seconds"),
           "entries": {"search": {"fetchedAt": now.isoformat(timespec="seconds"), "records": recs}}}
    return recs, st, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"


def collect(today: datetime.date, regions=("osaka", "kobe"), long_horizon: int = 45,
            tiget_detail_budget: int = 40, now: datetime.datetime = None) -> tuple:
    """추가 소스 전체 수집. (records, report) — 소스별 실패 격리.

    report["cache_files"] 에 {상대경로: 텍스트} 가 담긴다(호출 측이 저장).
    """
    if now is None:
        now = datetime.datetime.now(JST)
    records = []
    report = {"sources": {}}
    team_names = _load_team_names()
    last = today + datetime.timedelta(days=long_horizon)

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

    # 2) TIGET 검색(HTML) + 상세(회장·시간) — 키워드당 3페이지까지
    st = {"pages_ok": 0, "pages_failed": 0, "cards": 0, "candidates": 0, "detail_ok": 0, "records": 0}
    try:
        import urllib.parse as _up
        cands = {}
        for kw in TIGET_KEYWORDS:
            for page in (1, 2, 3):
                url = "https://tiget.net/events?q%%5Bwords%%5D=%s&sort=play_date%s" % (
                    _up.quote(kw), ("&page=%d" % page) if page > 1 else "")
                try:
                    text = http_get(url, timeout=20)
                    got = parse_tiget_list(text, today, long_horizon, regions)
                    st["pages_ok"] += 1
                    st["cards"] += len(got)
                except Exception as exc:  # noqa: BLE001
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append("%s p%d %s" % (kw, page, type(exc).__name__))
                    break
                for r in got:
                    text2 = r["title"] + " " + " ".join(r.get("lineup") or [])
                    if is_idol_relevant(text2, team_names) or (kw in FANMEET_KEYWORDS
                                                               and is_fanmeet_idol(r, team_names=team_names)):
                        cands.setdefault(r["tigetId"], r)
                if got and max(x["date"] for x in got) > last.isoformat():
                    break
                time.sleep(0.7)
        st["candidates"] = len(cands)
        for r in list(cands.values())[:tiget_detail_budget]:
            if not r.get("date"):
                continue
            try:
                dtext = http_get(r["detailUrl"], timeout=20)
                info = parse_tiget_detail(dtext)
                st["detail_ok"] += 1
            except Exception as exc:  # noqa: BLE001
                st.setdefault("errors", []).append("detail %s %s" % (r["tigetId"], type(exc).__name__))
                time.sleep(0.5)
                continue
            if info.get("venue"):
                r["venue"] = info["venue"]
            if info.get("openTime"):
                r["openTime"] = info["openTime"]
            if info.get("startTime"):
                r["startTime"] = info["startTime"]
                r["timeText"] = "START %s" % info["startTime"]
            if not r.get("venue"):
                continue
            if _NOT_IDOL.search(r["venue"]):
                continue
            records.append(r)
            st["records"] += 1
            time.sleep(0.5)
    except Exception as exc:  # noqa: BLE001
        st["error"] = type(exc).__name__
    report["sources"]["tiget"] = st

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
                t = http_get("https://gorillahall.jp/archives/schedule-date/%d-%d" % (yy, mm), timeout=20)
                s["pages_ok"] += 1
                got.extend(parse_gorilla_month(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("gorilla", gorilla, "GORILLA HALL OSAKA")

    def zepp(slug, venue, source):
        def _f(s):
            got = []
            for (yy, mm) in ym:
                try:
                    t = http_get("https://www.zepp.co.jp/hall/%s/schedule/?_y=%d&_m=%d" % (slug, yy, mm), timeout=20)
                    s["pages_ok"] += 1
                    got.extend(parse_zepp_month(t, venue, source=source))
                except Exception:  # noqa: BLE001
                    s["pages_failed"] += 1
                time.sleep(0.7)
            return got
        return _f
    _run("zepp_namba", zepp("namba", "Zepp Namba(OSAKA)", "zepp_namba"), "Zepp Namba")
    _run("zepp_bayside", zepp("osakabayside", "Zepp Osaka Bayside", "zepp_bayside"), "Zepp Osaka Bayside")

    def hatch(s):
        got = []
        for idx, (yy, mm) in enumerate(ym):
            try:
                t = http_get("https://www.namba-hatch.com/schedule.php?add=%d" % idx, timeout=20)
                s["pages_ok"] += 1
                got.extend(parse_namba_hatch(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("namba_hatch", hatch, "なんばHatch")

    def sunhall(s):
        try:
            t = http_get("https://sunhall.jp/events/event/", timeout=20)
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
                t = http_get("http://www.muse-live.com/esaka/schedule.html?year=%d&month=%02d" % (yy, mm),
                             timeout=20, encoding="shift_jis")
                s["pages_ok"] += 1
                got.extend(parse_esaka_muse(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("esaka_muse", esaka, "ESAKA MUSE")

    def kyoto_muse(s):
        got = []
        for (yy, mm) in ym:
            try:
                t = http_get("http://www.muse-live.com/kyoto/liveschedule.html?year=%d&month=%02d" % (yy, mm),
                             timeout=20, encoding="shift_jis")
                s["pages_ok"] += 1
                got.extend(parse_esaka_muse(
                    t, yy, mm, venue="KYOTO MUSE", source="kyoto_muse", region="other",
                    base_url="http://www.muse-live.com/kyoto/liveschedule.html"))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("kyoto_muse", kyoto_muse, "KYOTO MUSE")

    def kobe_world(s):
        got = []
        for (yy, mm) in ym:
            try:
                t = http_get("https://www.kobe-spokyo.jp/world-kobe/cal_event?ym=%04d%02d" % (yy, mm), timeout=20)
                s["pages_ok"] += 1
                got.extend(parse_kobe_world(t, yy, mm))
            except Exception:  # noqa: BLE001
                s["pages_failed"] += 1
            time.sleep(0.7)
        return got
    _run("kobe_world", kobe_world, "神戸ワールド記念ホール")

    # 4) LivePocket 메인 검색(SSR 카드) + 상세 JSON-LD(24h 캐시·회당 예산)
    matcher = _load_team_matcher()
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0,
          "details_cached": 0, "details_fetched": 0, "details_failed": 0}
    try:
        import urllib.parse as _up
        lp_records = []
        for pref, pregion in LP_PREFS:
            page = 1
            while page <= LP_MAX_PAGES:
                url = LP_SEARCH_URL % (_up.quote(LP_CATEGORY), _up.quote(pref), page)
                try:
                    text = http_get(url, timeout=20)
                    st["pages_ok"] += 1
                except Exception as exc:  # noqa: BLE001
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append(
                        "livepocket %s p%d %s" % (pref, page, type(exc).__name__))
                    break
                n_cards, mind = livepocket_page_state(text)
                st["records"] += n_cards
                for r in parse_livepocket_search(text, today, long_horizon, pregion):
                    if is_livepocket_idol(r, matcher):
                        lp_records.append(r)
                        st["kept"] += 1
                time.sleep(0.5)
                if n_cards < LP_PAGE_SIZE or (mind and mind < today.isoformat()):
                    break
                page += 1
        # 악수회·사인회·물관회 등 팬 접촉형 키워드 검색 (2026-12-26 세나님 승인).
        # word 검색 결과에는 pref 가 다른 도도시가 섎이므로 요청한 pref 와 같은 것만 받는다.
        for kw in FANMEET_KEYWORDS:
            for pref, pregion in LP_PREFS:
                url = LP_WORD_SEARCH_URL % (_up.quote(LP_CATEGORY), _up.quote(kw), _up.quote(pref))
                try:
                    text = http_get(url, timeout=20)
                    st["pages_ok"] += 1
                except Exception as exc:  # noqa: BLE001
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append(
                        "livepocket word %s %s %s" % (kw, pref, type(exc).__name__))
                    continue
                st["word_pages"] = st.get("word_pages", 0) + 1
                for r in parse_livepocket_search(text, today, long_horizon, pregion):
                    if (r.get("venuePrefecture") or "") != pref:
                        continue
                    if is_fanmeet_idol(r, matcher=matcher):
                        lp_records.append(r)
                        st["kept"] += 1
                time.sleep(0.5)
        dstats, lp_cache_text = apply_livepocket_details(
            lp_records, os.path.join(BASE, LP_CACHE_REL), now, budget=LP_DETAIL_BUDGET)
        st["details_cached"] = dstats["cached"]
        st["details_fetched"] = dstats["fetched"]
        st["details_failed"] = dstats["failed"]
        records.extend(lp_records)
        cache_files[LP_CACHE_REL] = lp_cache_text
    except Exception as exc:  # noqa: BLE001
        st["error"] = type(exc).__name__
    report["sources"]["livepocket"] = st

    # 5) Eventernote — 장소 5곳 + 오사카 월 검색(이번 달·다음 2개월)
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "kept": 0}
    try:
        en_records = []
        for pid, vname, pregion in EVENTENTERNOTE_PLACES:
            page = 1
            while page <= EN_PLACE_MAX_PAGES:
                url = "https://www.eventernote.com/places/%d/events?limit=30&page=%d" % (pid, page)
                try:
                    text = http_get(url, timeout=20)
                    st["pages_ok"] += 1
                except Exception as exc:  # noqa: BLE001
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append(
                        "eventernote place %d p%d %s" % (pid, page, type(exc).__name__))
                    break
                rows = _eventernote_rows(text, venue_fallback=vname)
                st["records"] += len(rows)
                for r in parse_eventernote_events(text, today, long_horizon, pregion, venue_fallback=vname):
                    if is_eventernote_idol(r, matcher):
                        en_records.append(r)
                        st["kept"] += 1
                dates = [r["date"] for r in rows if r.get("date")]
                time.sleep(0.6)
                if len(rows) < EN_PAGE_SIZE or not dates or min(dates) < today.isoformat():
                    break
                page += 1
        for (yy, mm) in ym:
            page = 1
            while page <= EN_MONTH_MAX_PAGES:
                url = ("https://www.eventernote.com/events/search?keyword=&year=%d&month=%d"
                       "&prefecture_id=%d&limit=30&page=%d") % (yy, mm, EVENTENTERNOTE_OSAKA_PREF, page)
                try:
                    text = http_get(url, timeout=20)
                    st["pages_ok"] += 1
                except Exception as exc:  # noqa: BLE001
                    st["pages_failed"] += 1
                    st.setdefault("errors", []).append(
                        "eventernote %04d-%02d p%d %s" % (yy, mm, page, type(exc).__name__))
                    break
                rows = _eventernote_rows(text)
                st["records"] += len(rows)
                for r in parse_eventernote_events(text, today, long_horizon, "osaka"):
                    if is_eventernote_idol(r, matcher):
                        en_records.append(r)
                        st["kept"] += 1
                dates = [r["date"] for r in rows if r.get("date")]
                time.sleep(0.6)
                if len(rows) < EN_PAGE_SIZE or not dates or min(dates) < today.isoformat():
                    break
                page += 1
        # 악수회·사인회·물관회 등 팬 접촉형 키워드 검색 (오사카·효고) — 2026-12-26 세나님 승인.
        # Eventernote 검색은 날짜 내림차순이라 오늘보다 이른 날이 나올 때까지 페이징한다.
        import urllib.parse as _up
        for kw in FANMEET_KEYWORDS:
            for pref_id, pregion in ((EVENTENTERNOTE_OSAKA_PREF, "osaka"), (EVENTENTERNOTE_HYOGO_PREF, "kobe")):
                page = 1
                while page <= EN_WORD_MAX_PAGES:
                    url = ("https://www.eventernote.com/events/search?keyword=%s"
                           "&prefecture_id=%d&limit=30&page=%d") % (_up.quote(kw), pref_id, page)
                    try:
                        text = http_get(url, timeout=20)
                        st["pages_ok"] += 1
                    except Exception as exc:  # noqa: BLE001
                        st["pages_failed"] += 1
                        st.setdefault("errors", []).append(
                            "eventernote word %s %d p%d %s" % (kw, pref_id, page, type(exc).__name__))
                        break
                    st["word_pages"] = st.get("word_pages", 0) + 1
                    rows = _eventernote_rows(text)
                    st["records"] += len(rows)
                    for r in parse_eventernote_events(text, today, long_horizon, pregion):
                        if is_eventernote_idol(r, matcher) or is_eventernote_fanmeet_idol(r, matcher):
                            en_records.append(r)
                            st["kept"] += 1
                    dates = [r["date"] for r in rows if r.get("date")]
                    time.sleep(0.6)
                    if len(rows) < EN_PAGE_SIZE or not dates or min(dates) < today.isoformat():
                        break
                    page += 1
        # 장소 페이지와 오늘의 월 검색에 같은 event id 가 나올 수 있어 한 번만 남긴다.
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

    # 6) LiveFans — 회장 6곳 '開催予定'(24h TTL 캐시·단일 스레드)
    try:
        lf_records, lf_st, lf_cache_text = collect_livefans(
            today, long_horizon, os.path.join(BASE, LF_CACHE_REL), now, matcher)
        report["sources"]["livefans"] = lf_st
        records.extend(lf_records)
        cache_files[LF_CACHE_REL] = lf_cache_text
    except Exception as exc:  # noqa: BLE001
        report["sources"]["livefans"] = {"records": 0, "error": type(exc).__name__}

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
            return names[:60]
    return []


def expand_idolgenba_lineups(records: list, budget: int = 40) -> dict:
    """카드에 'ほかN組 →' 로 잘린 출연진을 상세 페이지 JSON-LD 로 확장한다."""
    st = {"truncated": 0, "fetched": 0, "failed": 0, "expanded": 0}
    for rec in records:
        url = rec.get("moreLineupUrl")
        if not url:
            continue
        st["truncated"] += 1
        if st["fetched"] >= budget:
            continue
        try:
            text = http_get(url, timeout=20)
            names = parse_idolgenba_detail_lineup(text)
            st["fetched"] += 1
            if names and len(names) > len(rec.get("lineup") or []):
                rec["lineup"] = names[:30]
                st["expanded"] += 1
        except Exception:  # noqa: BLE001
            st["failed"] += 1
        time.sleep(0.8)
    return st
