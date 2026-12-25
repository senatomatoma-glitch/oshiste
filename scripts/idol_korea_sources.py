# -*- coding: utf-8 -*-
"""오시스테(推しステ) 한국 K-POP 자동 수집 소스 — Ticketlink·NOL(인터파크)·NOL World·KSPO 올림픽공원·INSPIRE Arena.

GitHub Actions(크레딧 0)에서 plain HTTP 만으로 읽히는 공개·무인증 엔드포인트만 쓴다
(2026-12-25 프로브 `/workspace/_work/oshiste-kr-probe-20261225/PROBE_REPORT.md` 검증):
- Ticketlink `mapi` JSON: https://mapi.ticketlink.co.kr/mapi/productList/show?categoryId=14&page=N (1~6쪽)
- NOL(인터파크) 한국판: https://nol.yanolja.com/ticket/genre/concert (Next.js RSC 페이로드)
- NOL World(영문): https://world.nol.com/en/ticket/genre/CONCERT/products (RSC, 1쪽만)
- KSPO 올림픽공원: POST https://www.ksponco.or.kr/olympicpark/eventInfo/eventInfoListAjax.es (이번 달 + 2개월)
- INSPIRE Arena: https://web-api.inspireresorts.com/api/v1/entertainment/inspire-arena/performances

규칙
- 단일 스레드·요청 사이 1.2초 대기. 결과는 data/idol_korea_auto.json 한 파일에 이벤트와
  generatedAt·소스별 리포트를 담아 두고 24시간 TTL 캐시로 재사용한다(5분 cron 마다 긁지 않는다).
- 손 큐레이션 정본(data/idol_korea_events.json)은 건드리지 않는다. 이 파일은 별도 자동 수집분이며
  sync_idol_stay.merge 단계에서 티켓 ID(ticketlink:{id}·nol:{id}·melon:{id})와
  팀 별칭·날짜·회장으로 중복을 거른다.
- K-POP/아이돌만 통과시킨다: data/idol_teams.json·idol_team_profiles.json 의 한국 아이돌 팀명 +
  모듈의 K-POP 활동명 힌트 + K-POP·아이돌 키워드. 트로트·클래식/오케스트라·뮤지컬·코미디·
  비아이돌 발라드·내한(외국 아티스트)·록 밴드 등은 제외한다. 프로브에서 경계 사례로 남은
  HYUKOH·Redoor·2Z·AxMxP 같은 비아이돌 밴드는 힌트에 없어 자동으로 빠진다.
- JSON-LD 정확성 가드: 없는 validFrom·endTime·price·InStock 을 지어 넣지 않는다.
  여기서 만드는 이벤트에는 ticketSaleStart·ticketInStock·soldOut 를 넣지 않는다.
"""
from __future__ import annotations

import datetime
import gzip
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
KOREA_AUTO_PATH = os.path.join(BASE, "data", "idol_korea_auto.json")
DEFAULT_TTL_HOURS = 24.0
REQUEST_DELAY = 1.2
DOW = ["월", "화", "수", "목", "금", "토", "일"]

TICKETLINK_URL = "https://mapi.ticketlink.co.kr/mapi/productList/show?categoryId=14&page=%d"
TICKETLINK_MAX_PAGES = 6
NOL_KR_URL = "https://nol.yanolja.com/ticket/genre/concert"
NOL_WORLD_URL = "https://world.nol.com/en/ticket/genre/CONCERT/products"
KSPO_URL = "https://www.ksponco.or.kr/olympicpark/eventInfo/eventInfoListAjax.es"
KSPO_DETAIL_URL = ("https://www.ksponco.or.kr/olympicpark/eventInfo/eventInfoView.es"
                   "?mid=a20301010100&evtSeq=%s")
INSPIRE_URL = "https://web-api.inspireresorts.com/api/v1/entertainment/inspire-arena/performances"
INSPIRE_DETAIL_BASE = "https://www.inspireresorts.com/en/entertainment/inspire-arena"

AUTO_TICKET_NOTE = "자동 수집 · 최신 정보는 공식 페이지에서 확인"
SOURCE_LABELS = {
    "ticketlink": "Ticketlink",
    "nol_kr": "NOL(인터파크)",
    "nol_world": "NOL World",
    "kspo": "KSPO 올림픽공원",
    "inspire": "INSPIRE Arena",
}
SOURCE_PRIORITY = {"ticketlink": 0, "nol_kr": 1, "nol_world": 2, "kspo": 3, "inspire": 4}


# --------------------------------------------------------------------------- HTTP

def _headers(accept: str = "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8") -> dict:
    return {"User-Agent": UA, "Accept": accept, "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8"}


def _decode_body(raw: bytes, encoding_header: str) -> str:
    if "gzip" in (encoding_header or "").lower():
        try:
            raw = gzip.decompress(raw)
        except Exception:  # noqa: BLE001 - 이미 평문이면 그대로 읽는다
            pass
    return raw.decode("utf-8", "replace")


def http_get(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers=_headers())
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return _decode_body(raw, resp.headers.get("Content-Encoding") or "")


def http_get_json(url: str, timeout: int = 25):
    return json.loads(http_get(url, timeout=timeout))


def http_post_json(url: str, payload, timeout: int = 25):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    hdrs = _headers("application/json")
    hdrs["Content-Type"] = "application/json;charset=UTF-8"
    req = urllib.request.Request(url, data=data, headers=hdrs, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        return json.loads(_decode_body(raw, resp.headers.get("Content-Encoding") or ""))


# --------------------------------------------------------------------------- 공통 문자열 도우미

def _norm_ws(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _match_norm(value) -> str:
    """매칭용 텍스트 — NFKC(전각 ＆·［］ → 반각) + 소문자 + 공백 정리."""
    return _norm_ws(unicodedata.normalize("NFKC", str(value or "")).lower())


def _alias_key(value) -> str:
    """별칭 비교 키 — 소문자·NFKC 후 문자/숫자/가나/한글만 남긴다."""
    s = _norm_ws(unicodedata.normalize("NFKC", str(value or "")).lower())
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def _alias_pattern(alias: str):
    a = _norm_ws(unicodedata.normalize("NFKC", str(alias or "")).lower())
    if not a:
        return None
    body = re.escape(a).replace(r"\ ", r"\s+")
    has_ascii = bool(re.search(r"[a-z0-9]", a))
    has_hangul = bool(re.search(r"[\uac00-\ud7a3]", a))
    if has_hangul and not has_ascii:
        if len(a) <= 2:
            # 두 글자 한글 이름(예: 설아·정한)은 다른 단어 안이 아니라 토큰 시작에서만 잡는다.
            return re.compile(r"(?<![\uac00-\ud7a3])" + body)
        return re.compile(body)
    return re.compile(r"(?<![a-z0-9])" + body + r"(?![a-z0-9])")


def _iso_date(value) -> str:
    """'2027-01-22' · '2027.01.22' · '2027/1/2' → 'YYYY-MM-DD' (실패 시 '')."""
    m = re.match(r"^\s*(\d{4})[.\-/](\d{1,2})[.\-/](\d{1,2})", str(value or ""))
    if not m:
        return ""
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return ""


def _date_label(start: datetime.date, end: datetime.date) -> str:
    def one(d):
        return "%d.%d.%d(%s)" % (d.year, d.month, d.day, DOW[d.weekday()])
    if start == end:
        return one(start)
    if start.year == end.year:
        return "%s–%d.%d(%s)" % (one(start), end.month, end.day, DOW[end.weekday()])
    return "%s–%s" % (one(start), one(end))


def _strip_tags(fragment) -> str:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", str(fragment or ""), flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    return _norm_ws(html.unescape(s))


# --------------------------------------------------------------------------- 티켓 URL → 중복 키

_TICKET_ID_RULES = (
    (re.compile(r"ticketlink\.co\.kr/product/(\d+)", re.I), "ticketlink"),
    (re.compile(r"nol\.yanolja\.com/ticket/products/(\d+)", re.I), "nol"),
    (re.compile(r"world\.nol\.com/[a-z]{2}/ticket/products/(\d+)", re.I), "nol"),
    (re.compile(r"nol\.yanolja\.com/ticket/places/\d+/products/(\d+)", re.I), "nol"),
    (re.compile(r"tickets\.interpark\.com/goods/(\d+)", re.I), "nol"),
    (re.compile(r"ticket\.melon\.com/performance/index\.htm\?[^#]*prodId=(\d+)", re.I), "melon"),
)


def ticket_keys_from_url(url) -> set:
    """공식 티켓 URL → 중복 비교용 키 집합. 같은 상품이면 어느 도메인이든 같은 키가 된다.

    예) https://nol.yanolja.com/ticket/products/26016656 → 'nol:26016656'
        https://world.nol.com/en/ticket/products/26016656 → 'nol:26016656' (같은 NOL 상품번호)
        https://tickets.interpark.com/goods/26017443 → 'nol:26017443'
    """
    u = str(url or "").strip()
    out = set()
    if not u:
        return out
    for rx, kind in _TICKET_ID_RULES:
        m = rx.search(u)
        if m:
            out.add("%s:%s" % (kind, m.group(1)))
    return out


def _ticket_label_for(url: str) -> str:
    u = str(url or "").lower()
    if "ticketlink.co.kr" in u:
        return "티켓링크"
    if "ticket.melon.com" in u:
        return "Melon Ticket"
    if "world.nol.com" in u:
        return "NOL World"
    if "nol.yanolja.com" in u or "interpark.com" in u:
        return "NOL 티켓"
    if "yes24.com" in u:
        return "YES24 티켓"
    if "naver.com" in u:
        return "NAVER 예매"
    return "공식 예매"


# --------------------------------------------------------------------------- K-POP 매처 (팀 DB + 힌트)

# 팀 DB(data/idol_teams.json·idol_team_profiles.json)의 evidence 에서 한국 아이돌로 확인되는 팀.
_KPOP_EVIDENCE_RX = re.compile(r"K-POP|케이팝|엔터테인먼트|보이그룹|걸그룹|보이 그룹|걸 그룹")

# 아직 팀 DB·프로필에 없거나 이름 표기가 달라 자동으로 못 잡는 K-POP 활동명.
# (그룹 키, 별칭들...) — 그룹 키는 별칭이 겹치면 자동으로 합쳐진다.
_KPOP_ACT_HINTS = (
    ("onf", ("ONF", "온앤오프")),
    ("fromis9", ("fromis_9", "fromis9", "프로미스나인")),
    ("kickflip", ("KickFlip", "킥플립")),
    ("boyfriend", ("BOYFRIEND", "보이프렌드")),
    ("idid", ("IDID", "아이디드")),
    ("kino", ("KINO", "키노")),
    ("seola", ("설아",)),
    ("epikhigh", ("EPIK HIGH", "에픽하이")),
    ("waterbam", ("워터밤", "WATERBAM")),
    ("hasungwoon", ("HA SUNG WOON", "하성운")),
    ("younghoon", ("YOUNGHOON", "영훈")),
    ("kimjaejoong", ("KIM JAE JOONG", "JAEJOONG", "김재중")),
    ("alphadriveone", ("ALPHA DRIVE ONE", "알파드라이브원", "ALD1")),
    ("zerobaseone", ("ZEROBASEONE", "ZB1")),
    ("ateez", ("ATEEZ", "에이티즈")),
    ("sf9", ("SF9", "에스에프나인")),
    ("cnblue", ("CNBLUE", "씨엔블루")),
    ("ftisland", ("FTISLAND", "에프티아일랜드")),
    ("nflying", ("N.Flying", "엔플라잉")),
    ("taeyeon", ("TAEYEON", "태연")),
    ("taeyong", ("TAEYONG", "태용")),
    ("theboyz", ("THE BOYZ", "더보이즈")),
    ("straykids", ("Stray Kids", "스트레이 키즈", "스트레이키즈")),
    ("ikon", ("iKON",)),
    ("mamamoo", ("MAMAMOO", "마마무")),
    ("plave", ("PLAVE", "플레이브")),
    ("katseye", ("KATSEYE", "캣츠아이")),
    ("rescene", ("RESCENE", "리센느")),
    ("ive", ("IVE", "아이브")),
    ("jypark", ("J.Y. Park", "JYP", "박진영")),
    ("jeongeunji", ("JEONG EUNJI", "정은지")),
    ("seoeunkwang", ("SEO EUN KWANG", "서은광")),
    ("leejunho", ("LEE JUNHO", "이준호")),
    ("jeonghanjoshua", ("JEONGHAN", "JOSHUA", "정한", "조슈아")),
    ("seventeen", ("SEVENTEEN", "세븐틴")),
    ("superjunior", ("SUPER JUNIOR", "SUPER JUNIOR-D&E", "슈퍼주니어")),
    ("bts", ("방탄소년단", "BTS")),
    ("blackpink", ("BLACKPINK", "블랙핑크")),
    ("twice", ("TWICE", "트와이스")),
    ("aespa", ("aespa", "에스파")),
    ("lesserafim", ("LE SSERAFIM", "르세라핌")),
    ("newjeans", ("NewJeans", "뉴진스")),
    ("nmixx", ("NMIXX", "엔믹스")),
    ("kep1er", ("Kep1er", "케플러")),
    ("babymonster", ("BABYMONSTER", "베이비몬스터")),
    ("enhypen", ("ENHYPEN", "엔하이픈")),
    ("txt", ("TOMORROW X TOGETHER", "TXT", "투모로우바이투게더")),
    ("riize", ("RIIZE", "라이즈")),
    ("boynextdoor", ("BOYNEXTDOOR", "보이넥스트도어")),
    ("tws", ("TWS", "투어스")),
    ("stayc", ("STAYC", "스테이씨")),
    ("viviz", ("VIVIZ", "비비지")),
    ("triples", ("tripleS", "트리플에스")),
    ("qwer", ("QWER",)),
    ("day6", ("DAY6", "데이식스")),
    ("kissoflife", ("KISS OF LIFE", "키스오브라이프")),
    ("treasure", ("TREASURE", "트레저")),
    ("winner", ("위너",)),
    ("monstax", ("MONSTA X", "몬스타엑스")),
    ("got7", ("GOT7", "갓세븐")),
    ("cravity", ("CRAVITY", "크래비티")),
    ("p1harmony", ("P1Harmony", "피원하모니")),
    ("btob", ("BTOB", "비투비")),
    ("apink", ("Apink", "에이핑크")),
    ("shinee", ("SHINee", "샤이니")),
    ("tvxq", ("동방신기", "TVXQ", "최강창민", "창민")),
    ("snsd", ("소녀시대", "Girls' Generation", "SNSD")),
    ("exo", ("EXO", "엑소")),
    ("nct", ("NCT", "엔시티")),
    ("nctwish", ("NCT WISH",)),
    ("iu", ("아이유",)),
    ("akmu", ("AKMU", "악뮤")),
)

# K-POP·아이돌 자체가 제목에 있는 경우(예: 'K-POP CONCERT·아이돌 페스티벌').
_KPOP_KEYWORD_RX = re.compile(r"K-?POP|케이팝|아이돌", re.I)

# K-POP 이 아니라고 확인되는 신호 — 팀명이 걸려도 이 단어가 제목에 있으면 뺀다.
# (예: 'XIA Musical Concert with Orchestra' — XIA(김준수) 이름이 있어도 뮤지컬·오케스트라라 제외)
_PERF_NOISE_RX = re.compile(
    r"트로트|미스터\s?트롯|미스트롯|현역가왕|트롯맨|"
    r"오케스트라|orchestra|교향악|필하모닉|심포니|symphony|오페라|opera|클래식|classical|국악|성악|리사이틀|독주회|"
    r"뮤지컬|musical|연극|낭독|리딩\s?드라마|"
    r"코미디|comedy|스탠드\s?업|stand[\s-]?up|개그|토크\s?콘서트|토크쇼|강연|특강|콘퍼런스|컨퍼런스|"
    r"시상식|박람회|전시회|엑스포|프리뷰|입시|모집|사인회|팬클럽|포토카드|응원봉|굿즈|"
    r"내한|"
    r"애니메이션|soundtrack|사운드트랙|성우|마술|매직|"
    r"발라드|트리뷰트|tribute|커버곡|"
    r"\[MD\]"
)

# 한국 밖 회장 표기 — NOL World 글로벌 목록에 섞여 들어오는 일본 공연을 끊는다.
_NON_KOREA_VENUE_RX = re.compile(
    r"TOKYO|OSAKA|NAGOYA|FUKUOKA|YOKOHAMA|SAITAMA|\bKOBE\b|KYOTO|HYOGO|AICHI|KANAGAWA|MIYAGI|HOKKAIDO|JAPAN",
    re.I)
_PLACEHOLDER_VENUE_RX = re.compile(r"(해당\s*없음|장소\s*없음|^N/A$|온라인|미정|추후)", re.I)

_MATCHER_CACHE = None


def _alias_groups_for_name(name) -> tuple:
    """이름 하나 → (대표 그룹 별칭들, 개별 부품 목록).

    - '더보이즈 (THE BOYZ)' → 대표 ['더보이즈 (THE BOYZ)', '더보이즈', 'THE BOYZ'], 부품 []
    - 'JX (김재중·김준수)' → 대표 ['JX (김재중·김준수)', 'JX', '김재중·김준수'], 부품 ['김재중', '김준수']
    - 'LUCY × 엔플라잉' → 대표 ['LUCY × 엔플라잉'], 부품 ['LUCY', '엔플라잉']

    부품은 각자 자기 그룹으로 등록한다 — 콤보 공연 이름이 서로 다른 두 팀을 한 그룹으로 묶어
    'N.Flying 단독 공연'과 'LUCY 단독 공연'을 같은 공연으로 착각하지 않게 한다.
    """
    s = _norm_ws(name)
    if not s:
        return [], []
    parens = re.findall(r"[（(]([^）)]+)[）)]", s)
    outside = _norm_ws(re.sub(r"[（(][^）)]+[）)]", " ", s))
    main = [s]
    if outside and outside != s:
        main.append(outside)
    for grp in parens:
        main.append(_norm_ws(grp))
    parts = []
    for chunk in [outside] + list(parens):
        bits = [b.strip() for b in re.split(r"[×·,/]", chunk) if b.strip()]
        if len(bits) > 1:
            for b in bits:
                if b not in parts:
                    parts.append(b)
    clean = []
    for a in main:
        a = _norm_ws(a)
        if a and a not in clean:
            clean.append(a)
    return clean, parts


def _read_json_file(path: str):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:  # noqa: BLE001 - 파일이 없어도 힌트만으로 계속
        return None


def _build_matcher() -> dict:
    """별칭 → 그룹(활동) 정규화 매처. 팀 DB·프로필의 한국 아이돌 팀 + 큐레이션 K-POP + 힌트."""
    parent = {}
    alias_gid = {}
    alias_src = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    def add(gid, names):
        g = find(gid)
        for nm in names:
            ak = _alias_key(nm)
            if not ak:
                continue
            if ak in alias_gid:
                union(g, alias_gid[ak])
            else:
                alias_gid[ak] = g
                alias_src[ak] = _norm_ws(nm)

    def add_name(name):
        """이름 하나(팀명·아티스트명·별칭)를 대표 그룹 + 부품별 자기 그룹으로 등록."""
        main, parts = _alias_groups_for_name(name)
        if not main:
            return
        add(_alias_key(main[0]) or main[0], main)
        for p in parts:
            add(_alias_key(p) or p, [p])

    # 1) 팀 DB·프로필에서 한국 아이돌 근거가 있는 팀
    for fname in ("idol_teams.json", "idol_team_profiles.json"):
        doc = _read_json_file(os.path.join(BASE, "data", fname)) or {}
        rows = doc.get("teams") if isinstance(doc, dict) else None
        for t in rows or []:
            if not isinstance(t, dict):
                continue
            if not _KPOP_EVIDENCE_RX.search(str(t.get("evidence") or "")):
                continue
            nm = _norm_ws(t.get("name"))
            if not nm:
                continue
            add_name(nm)
            for alias in (t.get("aliases") or []):
                add_name(str(alias))
            if t.get("nameKo"):
                add_name(str(t.get("nameKo")))

    # 2) 손 큐레이션 한국 K-POP 일정의 아티스트명
    doc = _read_json_file(os.path.join(BASE, "data", "idol_korea_events.json")) or {}
    for e in (doc.get("events") or []):
        if not isinstance(e, dict):
            continue
        nm = _norm_ws(e.get("artist"))
        if nm:
            add_name(nm)

    # 3) 모듈 힌트
    for gid, names in _KPOP_ACT_HINTS:
        add(gid, names)

    rules = []
    for ak in sorted(alias_gid):
        src = alias_src[ak] or ak
        if len(re.sub(r"[^0-9a-z\uac00-\ud7a3]", "", ak)) < 2:
            continue
        if re.fullmatch(r"[0-9a-z.&'\-]+", src.strip().lower()):
            # ASCII 별칭은 3글자 이상만('OW'·'IU' 같은 짧은 문자열 오탐 방지)
            if len(ak) < 3:
                continue
        rx = _alias_pattern(src)
        if rx is not None:
            rules.append((rx, find(alias_gid[ak])))
    return {"rules": rules}


def get_matcher(refresh: bool = False) -> dict:
    global _MATCHER_CACHE
    if refresh or _MATCHER_CACHE is None:
        _MATCHER_CACHE = _build_matcher()
    return _MATCHER_CACHE


def match_keys(text, matcher: dict = None) -> frozenset:
    """텍스트에 걸린 K-POP 활동(그룹) 키 집합. 중복 비교에 쓴다."""
    matcher = matcher or get_matcher()
    t = _match_norm(text)
    if not t:
        return frozenset()
    hits = set()
    for rx, gid in matcher["rules"]:
        if rx.search(t):
            hits.add(gid)
    return frozenset(hits)


def is_kpop_text(text, matcher: dict = None) -> bool:
    """K-POP·아이돌 공연인가. 제외 신호(트로트·클래식·뮤지컬·코미디·내한 등)가 먼저다."""
    t = _match_norm(text)
    if not t:
        return False
    if _PERF_NOISE_RX.search(t):
        return False
    if _KPOP_KEYWORD_RX.search(t):
        return True
    return bool(match_keys(t, matcher))


def is_kpop_candidate(rec: dict, matcher: dict = None) -> bool:
    """수집 후보 1건이 오시스테에 실을 K-POP 한국 공연인지."""
    if not isinstance(rec, dict):
        return False
    title = _norm_ws(rec.get("title"))
    venue = _norm_ws(rec.get("venueRaw") or rec.get("venue"))
    if not title or not rec.get("start"):
        return False
    if not venue or _PLACEHOLDER_VENUE_RX.search(venue) or _NON_KOREA_VENUE_RX.search(venue):
        return False
    text = title + " " + " ".join(str(x) for x in (rec.get("lineup") or []))
    return is_kpop_text(text, matcher)


# --------------------------------------------------------------------------- 회장 정규화

# (정규식, 정규 회장명(KOREA_VENUE_MASTER 키), 지역 라벨)
_VENUE_RULES = (
    (re.compile(r"KSPO\s*DOME|체조\s*경기장|올림픽공원\s*체조", re.I), "올림픽공원 KSPO DOME", "서울"),
    (re.compile(r"티켓링크\s*라이브\s*아레나|ticketlink\s*live\s*arena", re.I),
     "올림픽공원 티켓링크 라이브 아레나", "서울"),
    (re.compile(r"올림픽공원\s*올림픽홀|올림픽홀|olympic\s*hall", re.I), "올림픽공원 올림픽홀", "서울"),
    (re.compile(r"고척\s*스카이\s*돔|gocheok", re.I), "고척스카이돔", "서울"),
    (re.compile(r"화정\s*체육관|hwajeong", re.I), "고려대학교 화정체육관", "서울"),
    (re.compile(r"세종대|대양홀", re.I), "세종대학교 대양홀", "서울"),
    (re.compile(r"KBS\s*아레나|KBS\s*ARENA", re.I), "KBS ARENA", "서울"),
    (re.compile(r"KBS\s*부산", re.I), "KBS 부산홀", "부산"),
    (re.compile(r"인스파이어|inspire\s*arena|네이버\s*아레나", re.I), "인스파이어 아레나 (INSPIRE Arena)", "인천"),
    (re.compile(r"킨텍스|kintex", re.I), "일산 킨텍스 (KINTEX)", "경기"),
    (re.compile(r"연세대학교?\s*대강당", re.I), "연세대학교 대강당", "서울"),
    (re.compile(r"큐브\s*컨벤션", re.I), "큐브컨벤션센터", "서울"),
    (re.compile(r"경희대.*평화의\s*전당|평화의\s*전당", re.I), "경희대학교 평화의전당", "서울"),
    (re.compile(r"가빈\s*아트홀", re.I), "가빈아트홀", "서울"),
    (re.compile(r"coex\s*artium|코엑스\s*아티움|코엑스아티움", re.I), "코엑스 아티움", "서울"),
    (re.compile(r"블루스퀘어|bluesquare", re.I), "블루스퀘어", "서울"),
    (re.compile(r"명화\s*라이브\s*홀|myunghwa\s*live", re.I), "명화라이브홀", "서울"),
    (re.compile(r"벡스코|bexco", re.I), "벡스코", "부산"),
)

_VENUE_FAMILY = {
    "올림픽공원 KSPO DOME": "kspodome",
    "올림픽공원 티켓링크 라이브 아레나": "ticketlinklivearena",
    "올림픽공원 올림픽홀": "olympichall",
    "고척스카이돔": "gocheokskydome",
    "고려대학교 화정체육관": "hwajeong",
    "세종대학교 대양홀": "sejongdayang",
    "KBS ARENA": "kbsarena",
    "KBS 부산홀": "kbsbusan",
    "인스파이어 아레나 (INSPIRE Arena)": "inspirearena",
    "일산 킨텍스 (KINTEX)": "kintex",
    "연세대학교 대강당": "yonseiauditorium",
    "큐브컨벤션센터": "cubeconvention",
    "경희대학교 평화의전당": "peacehall",
    "가빈아트홀": "gabinarthall",
    "코엑스 아티움": "coexartium",
    "블루스퀘어": "bluesquare",
    "명화라이브홀": "myunghwalivehall",
    "벡스코": "bexco",
}

_AREA_LABELS = {
    "서울": "서울", "부산": "부산", "부산시": "부산", "경기": "경기", "인천": "인천", "대구": "대구",
    "대전": "대전", "광주": "광주", "울산": "울산", "제주": "제주", "강원": "강원", "충북": "충북",
    "충남": "충남", "전북": "전북", "전남": "전남", "경북": "경북", "경남": "경남",
    "seoul": "서울", "busan": "부산", "gyeonggi": "경기", "incheon": "인천", "daegu": "대구",
    "daejeon": "대전", "gwangju": "광주", "ulsan": "울산", "jeju": "제주",
}
_REGION_TEXT_RULES = (
    (re.compile(r"부산|busan|벡스코|bexco", re.I), "부산"),
    (re.compile(r"인천|인스파이어|inspire|송도|incheon", re.I), "인천"),
    (re.compile(r"고양|킨텍스|kintex|수원|성남|용인|안양|안산|일산|goyang", re.I), "경기"),
    (re.compile(r"대구|daegu", re.I), "대구"),
    (re.compile(r"대전|daejeon", re.I), "대전"),
    (re.compile(r"광주|gwangju", re.I), "광주"),
    (re.compile(r"울산|ulsan", re.I), "울산"),
    (re.compile(r"제주|jeju", re.I), "제주"),
    (re.compile(r"서울|seoul|올림픽공원|고척|코엑스|coex|블루스퀘어|bluesquare|연세대|경희대|큐브컨벤션|"
                r"가빈아트홀|명화라이브|KBS\s*아레나|KBS\s*ARENA|세종대|화정체육관|무신사|홍대|건국대|"
                r"한양대|이화여대|광운대|서강대|숙명여대|동국대|중앙대|국민대|잠실|장충|예스24", re.I), "서울"),
)


def canonical_venue(raw) -> tuple:
    """회장 문자열 → (정규 회장명, 지역 라벨). 모르는 회장은 공백만 정리해 그대로 둔다."""
    v = _norm_ws(raw)
    if not v:
        return "", ""
    for rx, name, area in _VENUE_RULES:
        if rx.search(v):
            return name, area
    return v, ""


def region_label_for(rec: dict, venue_area: str = "") -> str:
    if venue_area:
        return venue_area
    a = _norm_ws(rec.get("area"))
    lbl = _AREA_LABELS.get(a) or _AREA_LABELS.get(a.lower())
    if lbl:
        return lbl
    text = " ".join([_norm_ws(rec.get("venueRaw")), _norm_ws(rec.get("venue")), a])
    for rx, reg in _REGION_TEXT_RULES:
        if rx.search(text):
            return reg
    return "전국"


def venue_family(venue) -> str:
    """중복 비교용 회장군(같은 회장의 다른 표기·다른 홀은 같은 키)."""
    v = _norm_ws(venue)
    if not v:
        return ""
    if v in _VENUE_FAMILY:
        return _VENUE_FAMILY[v]
    low = _match_norm(v)
    for key, fam in _VENUE_FAMILY.items():
        if _match_norm(key) in low:
            return fam
    return re.sub(r"[^0-9a-z\uac00-\ud7a3]+", "", low)


# --------------------------------------------------------------------------- 소스별 파서

def _ticketlink_rows(payload) -> list:
    if isinstance(payload, dict):
        data = payload.get("data")
        rows = data.get("result") if isinstance(data, dict) else None
        if rows is None:
            rows = payload.get("result")
    elif isinstance(payload, list):
        rows = payload
    else:
        rows = None
    return rows if isinstance(rows, list) else []


def _ms_to_date(ms) -> str:
    try:
        return datetime.datetime.fromtimestamp(int(ms) / 1000.0, JST).date().isoformat()
    except Exception:  # noqa: BLE001
        return ""


def parse_ticketlink_products(payload) -> list:
    """Ticketlink mapi `productList/show` JSON → 후보 목록."""
    out = []
    for p in _ticketlink_rows(payload):
        if not isinstance(p, dict):
            continue
        pid = str(p.get("productId") or "").strip()
        name = _norm_ws(p.get("productName"))
        if not pid or not name:
            continue
        start = _ms_to_date(p.get("startDate"))
        end = _ms_to_date(p.get("endDate")) or start
        if not start:
            continue
        if end < start:
            end = start
        url = "https://www.ticketlink.co.kr/product/%s" % pid
        out.append({
            "source": "ticketlink",
            "sourceId": pid,
            "title": name,
            "venueRaw": _norm_ws(p.get("hallName")),
            "area": _norm_ws(p.get("locationName")),
            "start": start,
            "end": end,
            "time": "",
            "ticketLinks": [{"label": "티켓링크", "url": url}],
            "detailUrl": url,
            "sourceUrl": "",
            "lineup": [],
        })
    return out


_NEXT_F_PUSH_RX = re.compile(r'self\.__next_f\.push\(\[1,("(?:[^"\\]|\\.)*")\]\)')


def _next_f_text(html_text: str) -> str:
    """Next.js App Router RSC 페이로드(self.__next_f.push)를 이어 붙여 평문으로."""
    src = str(html_text or "")
    chunks = _NEXT_F_PUSH_RX.findall(src)
    if not chunks:
        return src
    out = []
    for c in chunks:
        try:
            out.append(json.loads(c))
        except Exception:  # noqa: BLE001
            continue
    return "".join(out)


def _extract_json_objects(buf: str, needle: str) -> list:
    """buf 안에서 needle 이 가리키는 JSON 객체를 순서대로 디코드해 돌려준다.

    needle 이 '{' 로 시작하면(i 가 객체 시작) 그 자리에서, 아니면
    (예: NOL KR '"type":"PRODUCT_ITEM","data":') needle 뒤의 '{' 에서 디코드한다.
    """
    dec = json.JSONDecoder()
    out = []
    idx = 0
    while True:
        i = buf.find(needle, idx)
        if i < 0:
            break
        if needle.startswith("{"):
            j = i
        else:
            j = buf.find("{", i + len(needle))
            if j < 0:
                break
        try:
            obj, end = dec.raw_decode(buf, j)
        except Exception:  # noqa: BLE001
            idx = i + len(needle)
            continue
        out.append(obj)
        idx = max(end, i + 1)
    return out


def _yy(y) -> int:
    y = int(y)
    return 2000 + y if y < 100 else y


_NOL_DATE_RANGE_RX = re.compile(
    r"(\d{2,4})\.(\d{1,2})\.(\d{1,2})\s*[~〜\-–]\s*(\d{2,4})\.(\d{1,2})\.(\d{1,2})")
_NOL_DATE_ONE_RX = re.compile(r"(\d{2,4})\.(\d{1,2})\.(\d{1,2})")


def parse_nol_date_info(date_info) -> tuple:
    """'27.01.01 ~ 27.01.02' → ('2027-01-01', '2027-01-02'). 실패 시 ('','')."""
    s = _norm_ws(date_info)
    m = _NOL_DATE_RANGE_RX.search(s)
    if m:
        try:
            a = datetime.date(_yy(m.group(1)), int(m.group(2)), int(m.group(3)))
            b = datetime.date(_yy(m.group(4)), int(m.group(5)), int(m.group(6)))
            return a.isoformat(), b.isoformat()
        except ValueError:
            return "", ""
    m = _NOL_DATE_ONE_RX.search(s)
    if m:
        try:
            a = datetime.date(_yy(m.group(1)), int(m.group(2)), int(m.group(3)))
            return a.isoformat(), a.isoformat()
        except ValueError:
            return "", ""
    return "", ""


def parse_nol_kr_list(html_text: str) -> list:
    """NOL(인터파크) 한국판 콘서트 목록 RSC → 후보 목록."""
    buf = _next_f_text(html_text)
    out = []
    seen = set()
    for it in _extract_json_objects(buf, '"type":"PRODUCT_ITEM","data":'):
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id") or "").split(":")[0].strip()
        title = _norm_ws(it.get("title"))
        if not pid or not title or pid in seen:
            continue
        start, end = parse_nol_date_info(it.get("dateInfo"))
        if not start:
            continue
        seen.add(pid)
        locs = it.get("locationDetails") or []
        venue = _norm_ws(locs[0] if isinstance(locs, list) and locs else "")
        url = "https://nol.yanolja.com/ticket/products/%s" % pid
        out.append({
            "source": "nol_kr",
            "sourceId": pid,
            "title": title,
            "venueRaw": venue,
            "area": "",
            "start": start,
            "end": end or start,
            "time": "",
            "ticketLinks": [{"label": "NOL 티켓", "url": url}],
            "detailUrl": url,
            "sourceUrl": "",
            "lineup": [],
        })
    return out


def parse_nol_world_list(html_text: str) -> list:
    """NOL World(영문) 콘서트 목록 RSC → 후보 목록."""
    buf = _next_f_text(html_text)
    out = []
    seen = set()
    for it in _extract_json_objects(buf, '{"goodsKey":"'):
        if not isinstance(it, dict) or not it.get("goodsCode"):
            continue
        code = str(it.get("goodsCode") or "").strip()
        title = _norm_ws(it.get("goodsName"))
        if not code or not title or code in seen:
            continue
        start = _iso_date(it.get("playStartDate"))
        end = _iso_date(it.get("playEndDate")) or start
        if not start:
            continue
        seen.add(code)
        url = "https://world.nol.com/en/ticket/products/%s" % code
        out.append({
            "source": "nol_world",
            "sourceId": code,
            "title": title,
            "venueRaw": _norm_ws(it.get("placeName")),
            "area": _norm_ws(it.get("regionName")),
            "start": start,
            "end": end if end >= start else start,
            "time": "",
            "ticketLinks": [{"label": "NOL World", "url": url}],
            "detailUrl": url,
            "sourceUrl": "",
            "lineup": [],
        })
    return out


def parse_kspo_month(payload) -> list:
    """KSPO 올림픽공원 `eventInfoListAjax.es` 응답 [[현재·예정…], [지난…]] → 후보 목록.

    지난 배열에도 '오늘 끝나는 진행 중 공연'이 들어와 있어 두 배열 모두 읽고,
    기간(end < today)은 뒤의 build 단계에서 거른다.
    """
    out = []
    seen = set()
    if not isinstance(payload, list):
        return out
    for arr in payload:
        if not isinstance(arr, list):
            continue
        for it in arr:
            if not isinstance(it, dict):
                continue
            seq = str(it.get("evtSeq") or "").strip()
            title = _norm_ws(it.get("title"))
            if not seq or not title or seq in seen:
                continue
            start = _iso_date(it.get("beginDt"))
            end = _iso_date(it.get("endDt")) or start
            if not start:
                continue
            seen.add(seq)
            links = []
            for key in ("evtLink", "rsvLink"):
                u = str(it.get(key) or "").strip()
                if u.startswith("http") and u not in [x["url"] for x in links]:
                    links.append({"label": _ticket_label_for(u), "url": u})
            detail = KSPO_DETAIL_URL % seq
            price = _norm_ws(it.get("tktPrc"))
            out.append({
                "source": "kspo",
                "sourceId": seq,
                "title": title,
                "venueRaw": _norm_ws(it.get("plc")),
                "area": "서울",
                "start": start,
                "end": end if end >= start else start,
                "time": _norm_ws(it.get("tm")),
                "price": price,
                "ticketLinks": links,
                "detailUrl": detail,
                "sourceUrl": detail,
                "lineup": [],
            })
    return out


_EN_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9,
    "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_EN_DATE_RX = re.compile(r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
                         r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+"
                         r"(\d{1,2})(?:,?\s*(\d{4}))?", re.I)


def _inspire_end_from_time(time_text: str, start_iso: str) -> str:
    """field_time('January 10, 2027 (Sun) 4:00 PM / …') 에서 시작일 이상인 가장 늦은 날짜를 찾는다."""
    if not start_iso:
        return ""
    try:
        start = datetime.date.fromisoformat(start_iso)
    except ValueError:
        return ""
    dates = []
    for m in _EN_DATE_RX.finditer(str(time_text or "")):
        mon = _EN_MONTHS.get(m.group(1).lower().rstrip("."))
        if not mon:
            continue
        day = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else start.year
        if not m.group(3) and mon < start.month:
            year += 1
        try:
            d = datetime.date(year, mon, day)
        except ValueError:
            continue
        if d >= start:
            dates.append(d)
    return max(dates).isoformat() if dates else ""


def parse_inspire_performances(payload) -> list:
    """INSPIRE Arena 공연 목록 JSON → 후보 목록(회장은 항상 인스파이어 아레나·인천)."""
    out = []
    if not isinstance(payload, list):
        return out
    for it in payload:
        if not isinstance(it, dict):
            continue
        nid = str(it.get("nid") or "").strip()
        title = _norm_ws(html.unescape(it.get("field_artist_name") or ""))
        if not title:
            title = _strip_tags(it.get("field_performance_title"))
        if not nid or not title:
            continue
        start = _iso_date(it.get("field_date"))
        if not start:
            continue
        end = _iso_date(it.get("field_to_")) or _inspire_end_from_time(it.get("field_time"), start) or start
        if end < start:
            end = start
        link = str(it.get("field_book_ticket_link") or "").strip()
        links = [{"label": _ticket_label_for(link), "url": link}] if link.startswith("http") else []
        alias = str(it.get("url_alias") or "").strip()
        if alias:
            detail = INSPIRE_DETAIL_BASE + (alias if alias.startswith("/") else "/" + alias)
        else:
            detail = INSPIRE_DETAIL_BASE + "/featured-performances"
        out.append({
            "source": "inspire",
            "sourceId": nid,
            "title": title,
            "venueRaw": "인스파이어 아레나",
            "area": "인천",
            "start": start,
            "end": end,
            "time": "",
            "ticketLinks": links,
            "detailUrl": detail,
            "sourceUrl": detail,
            "lineup": [],
        })
    return out


# --------------------------------------------------------------------------- 수집 오케스트레이션

def collect_all(today: datetime.date, now: datetime.datetime, delay: float = None) -> tuple:
    """5개 소스 전체 수집 → (후보 목록, 리포트). 소스 하나가 실패해도 나머지로 계속한다."""
    if delay is None:
        delay = REQUEST_DELAY
    report = {"sources": {}}
    candidates = []

    def _sleep():
        if delay and delay > 0:
            time.sleep(delay)

    # 1) Ticketlink — 콘서트 카테고리 1~6쪽
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "errors": []}
    for page in range(1, TICKETLINK_MAX_PAGES + 1):
        try:
            payload = http_get_json(TICKETLINK_URL % page)
        except Exception as exc:  # noqa: BLE001
            st["pages_failed"] += 1
            st["errors"].append("p%d %s" % (page, type(exc).__name__))
            break
        st["pages_ok"] += 1
        got = parse_ticketlink_products(payload)
        st["records"] += len(got)
        candidates.extend(got)
        paging = {}
        if isinstance(payload, dict) and isinstance(payload.get("data"), dict):
            paging = payload["data"].get("paging") or {}
        page_count = paging.get("pageCount") if isinstance(paging, dict) else None
        if not got or (isinstance(page_count, int) and page >= page_count):
            break
        _sleep()
    report["sources"]["ticketlink"] = st
    _sleep()

    # 2) NOL(인터파크) 한국판 콘서트 1쪽
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "errors": []}
    try:
        got = parse_nol_kr_list(http_get(NOL_KR_URL))
        st["pages_ok"] += 1
        st["records"] = len(got)
        candidates.extend(got)
    except Exception as exc:  # noqa: BLE001
        st["pages_failed"] += 1
        st["errors"].append(type(exc).__name__)
    report["sources"]["nol_kr"] = st
    _sleep()

    # 3) NOL World(영문) 콘서트 1쪽
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "errors": []}
    try:
        got = parse_nol_world_list(http_get(NOL_WORLD_URL))
        st["pages_ok"] += 1
        st["records"] = len(got)
        candidates.extend(got)
    except Exception as exc:  # noqa: BLE001
        st["pages_failed"] += 1
        st["errors"].append(type(exc).__name__)
    report["sources"]["nol_world"] = st
    _sleep()

    # 4) KSPO 올림픽공원 — 이번 달 + 다음 2개월
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "errors": []}
    y, m = today.year, today.month
    months = []
    for _ in range(3):
        months.append("%04d%02d" % (y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    for ym in months:
        try:
            payload = http_post_json(KSPO_URL, {"nowYM": ym, "plcCd": ""})
            st["pages_ok"] += 1
            got = parse_kspo_month(payload)
            st["records"] += len(got)
            candidates.extend(got)
        except Exception as exc:  # noqa: BLE001
            st["pages_failed"] += 1
            st["errors"].append("%s %s" % (ym, type(exc).__name__))
        _sleep()
    report["sources"]["kspo"] = st

    # 5) INSPIRE Arena 공연 목록
    st = {"pages_ok": 0, "pages_failed": 0, "records": 0, "errors": []}
    try:
        got = parse_inspire_performances(http_get_json(INSPIRE_URL))
        st["pages_ok"] += 1
        st["records"] = len(got)
        candidates.extend(got)
    except Exception as exc:  # noqa: BLE001
        st["pages_failed"] += 1
        st["errors"].append(type(exc).__name__)
    report["sources"]["inspire"] = st

    report["candidates"] = len(candidates)
    return candidates, report


# --------------------------------------------------------------------------- 후보 → 이벤트

_PACKAGE_PREFIX_RX = re.compile(r"^\s*[\[［]\s*Play\s*[&＆]\s*Stay\s*[\]］]\s*", re.I)
_PACKAGE_SUFFIX_RX = re.compile(r"\s*\+\s*Hotels?\s*$", re.I)


def clean_title(title) -> str:
    """공식 제목 정리 — HTML 엔티티·공백, NOL 호텔 패키지 접두/접미([Play&Stay] · +Hotels)만 턴다."""
    s = _norm_ws(html.unescape(str(title or "")))
    s = _PACKAGE_PREFIX_RX.sub("", s)
    s = _PACKAGE_SUFFIX_RX.sub("", s)
    return _norm_ws(s)


def _candidate_ticket_keys(rec: dict) -> set:
    keys = set()
    for link in rec.get("ticketLinks") or []:
        if isinstance(link, dict):
            keys |= ticket_keys_from_url(link.get("url"))
        else:
            keys |= ticket_keys_from_url(link)
    return keys


def _dates_overlap(a_start: str, a_end: str, b_start: str, b_end: str) -> bool:
    if not a_start or not b_start:
        return False
    a_end = a_end or a_start
    b_end = b_end or b_start
    return a_start <= b_end and b_start <= a_end


def candidate_to_event(rec: dict, matcher: dict = None) -> dict:
    """후보 1건 → 공개 카드용 이벤트(region=korea · nook=false · availability na)."""
    start = datetime.date.fromisoformat(rec["start"])
    end = datetime.date.fromisoformat(rec.get("end") or rec["start"])
    if end < start:
        end = start
    title = clean_title(rec.get("title"))
    links = []
    seen_urls = set()
    for link in rec.get("ticketLinks") or []:
        if not isinstance(link, dict):
            continue
        url = str(link.get("url") or "").strip()
        if not url.startswith("http") or url in seen_urls:
            continue
        seen_urls.add(url)
        links.append({"label": str(link.get("label") or _ticket_label_for(url)), "url": url})
    venue = _norm_ws(rec.get("venue") or rec.get("venueRaw"))
    ev = {
        "id": "kr-auto-%s-%s" % (rec.get("source") or "src", re.sub(r"[^0-9A-Za-z_-]+", "", str(rec.get("sourceId") or ""))),
        "regionLabel": rec.get("regionLabel") or region_label_for(rec),
        "artist": title,
        "tour": "",
        "venue": venue,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "time": _norm_ws(rec.get("time")),
        "ticketNote": AUTO_TICKET_NOTE,
        "ticketLinks": links,
        "detailUrl": str(rec.get("detailUrl") or ""),
        "searchQuery": "",
        "search": " ".join(x for x in (title, venue, _norm_ws(rec.get("venueRaw")), str(rec.get("regionLabel") or "")) if x).lower(),
        "dateLabel": _date_label(start, end),
        "stay": {"mode": "fixed", "checkin": start.isoformat(),
                 "checkout": (end + datetime.timedelta(days=1)).isoformat(),
                 "nights": (end - start).days + 1, "adults": 2},
        "nook": False,
        "cat": "kpop",
        "catLabel": "K-POP",
        "region": "korea",
        "lineup": [],
        "auto": True,
        "koreaAuto": True,
        "sourceSite": str(rec.get("source") or ""),
    }
    if rec.get("price"):
        ev["price"] = _norm_ws(rec.get("price"))
    if rec.get("sourceUrl"):
        ev["sourceUrl"] = str(rec.get("sourceUrl"))
    return ev


def _merge_candidate(dst: dict, src: dict) -> None:
    """같은 공연을 가리키는 후보의 빈 필드만 채운다(주 소스 우선)."""
    have = {l.get("url") for l in (dst.get("ticketLinks") or []) if isinstance(l, dict)}
    for link in src.get("ticketLinks") or []:
        if isinstance(link, dict) and link.get("url") and link["url"] not in have:
            dst.setdefault("ticketLinks", []).append(dict(link))
            have.add(link["url"])
    for key in ("time", "price", "detailUrl", "sourceUrl"):
        if not dst.get(key) and src.get(key):
            dst[key] = src[key]
    # 합친 뒤 중복 키를 다시 계산한다
    dst["_tk"] = _candidate_ticket_keys(dst)
    dst["_mk"] = match_keys(clean_title(dst.get("title")) + " " + " ".join(dst.get("lineup") or []), get_matcher())
    dst["_vf"] = venue_family(dst.get("venue"))


def build_auto_events(candidates: list, today: datetime.date, matcher: dict = None) -> tuple:
    """후보 → K-POP 필터·회장 정규화·소스 간 중복 제거 → 이벤트 목록. (events, stats)."""
    matcher = matcher or get_matcher()
    stats = {"candidates": len(candidates), "filtered_out": 0, "past": 0, "duplicates": 0,
             "kept": 0, "accepted": {}}
    accepted = []
    for rec in candidates or []:
        if not isinstance(rec, dict):
            continue
        src = str(rec.get("source") or "")
        start = str(rec.get("start") or "")
        end = str(rec.get("end") or start)
        if not start or end < today.isoformat():
            stats["past"] += 1
            continue
        if not is_kpop_candidate(rec, matcher):
            stats["filtered_out"] += 1
            continue
        stats["accepted"][src] = stats["accepted"].get(src, 0) + 1
        c = dict(rec)
        venue, area = canonical_venue(c.get("venueRaw"))
        c["venue"] = venue
        c["regionLabel"] = region_label_for(c, area)
        accepted.append(c)

    def sort_key(c):
        pkg = 1 if _PACKAGE_PREFIX_RX.search(str(c.get("title") or "")) else 0
        return (SOURCE_PRIORITY.get(c.get("source"), 9), pkg, c.get("start") or "", str(c.get("sourceId") or ""))

    accepted.sort(key=sort_key)
    kept = []
    for c in accepted:
        c["_tk"] = _candidate_ticket_keys(c)
        c["_mk"] = match_keys(clean_title(c.get("title")) + " " + " ".join(c.get("lineup") or []), matcher)
        c["_vf"] = venue_family(c.get("venue"))
        dup = None
        if c["_tk"]:
            for k in kept:
                if k["_tk"] and (c["_tk"] & k["_tk"]):
                    dup = k
                    break
        if dup is None and c["_mk"] and c["_vf"]:
            for k in kept:
                if (k["_vf"] == c["_vf"] and k["_mk"] and (k["_mk"] & c["_mk"])
                        and _dates_overlap(c["start"], c["end"], k["start"], k["end"])):
                    dup = k
                    break
        if dup is not None:
            _merge_candidate(dup, c)
            stats["duplicates"] += 1
            continue
        kept.append(c)

    events = []
    for c in kept:
        rec = {k: v for k, v in c.items() if not k.startswith("_")}
        ev = candidate_to_event(rec, matcher)
        if ev.get("id") and ev.get("artist") and ev.get("ticketLinks"):
            events.append(ev)
    events.sort(key=lambda e: (e["start"], e["id"]))
    stats["kept"] = len(events)
    return events, stats


# --------------------------------------------------------------------------- 기존 일정과 병합

def _event_ticket_keys(ev: dict) -> set:
    keys = set()
    for link in ev.get("ticketLinks") or []:
        if isinstance(link, dict):
            keys |= ticket_keys_from_url(link.get("url"))
        else:
            keys |= ticket_keys_from_url(link)
    keys |= ticket_keys_from_url(ev.get("ticketUrl"))
    return keys


def merge_korea_auto_events(events: list, auto_events: list, today: datetime.date,
                            matcher: dict = None) -> tuple:
    """기존 일정 + 한국 자동 수집분. 티켓 ID가 같거나 (팀 별칭 ∩ · 같은 회장군 · 기간 겹침)이면
    기존 쪽을 남기고 자동 수집분을 버린다(손 큐레이션 정본 우선). (events, stats)."""
    matcher = matcher or get_matcher()
    seen_tk = set()
    seen_rows = []
    for e in events or []:
        if not isinstance(e, dict):
            continue
        tk = _event_ticket_keys(e)
        seen_tk |= tk
        mk = match_keys(str(e.get("artist") or "") + " " + str(e.get("tour") or ""), matcher)
        vf = venue_family(e.get("venue") or "")
        seen_rows.append((mk, vf, str(e.get("start") or ""), str(e.get("end") or e.get("start") or "")))
    out = list(events or [])
    kept = dropped = 0
    for e in sorted(auto_events or [], key=lambda x: (x.get("start") or "", x.get("id") or "")):
        if not isinstance(e, dict) or not e.get("id"):
            continue
        end = str(e.get("end") or e.get("start") or "")
        if end < today.isoformat():
            continue
        tk = _event_ticket_keys(e)
        if tk and (tk & seen_tk):
            dropped += 1
            continue
        mk = match_keys(str(e.get("artist") or "") + " " + str(e.get("tour") or ""), matcher)
        vf = venue_family(e.get("venue") or "")
        dup = False
        if mk and vf:
            for omk, ovf, os_, oe_ in seen_rows:
                if ovf != vf or not omk or not (omk & mk):
                    continue
                if _dates_overlap(str(e.get("start") or ""), end, os_, oe_):
                    dup = True
                    break
        if dup:
            dropped += 1
            continue
        out.append(e)
        kept += 1
        seen_tk |= tk
        seen_rows.append((mk, vf, str(e.get("start") or ""), end))
    out.sort(key=lambda x: (x.get("start") or "", 1 if x.get("auto") else 0))
    return out, {"korea_auto_kept": kept, "korea_auto_dropped": dropped}


# --------------------------------------------------------------------------- 캐시(TTL) + 진입점

def _cache_age_hours(doc, now: datetime.datetime):
    try:
        prev = datetime.datetime.fromisoformat(str(doc.get("generatedAt") or ""))
        if prev.tzinfo is None:
            prev = prev.replace(tzinfo=JST)
        return (now - prev).total_seconds() / 3600.0
    except Exception:  # noqa: BLE001
        return None


def _events_after(events, today: datetime.date) -> list:
    return [e for e in (events or []) if isinstance(e, dict) and e.get("id")
            and str(e.get("end") or e.get("start") or "") >= today.isoformat()]


def _curated_korea_events(today: datetime.date) -> list:
    """손 큐레이션 정본(data/idol_korea_events.json)의 아직 안 끝난 일정."""
    doc = _read_json_file(os.path.join(BASE, "data", "idol_korea_events.json")) or {}
    return _events_after(doc.get("events") if isinstance(doc, dict) else None, today)


def ttl_hours_from_env(default: float = DEFAULT_TTL_HOURS) -> float:
    try:
        v = float(os.environ.get("IDOL_KOREA_AUTO_HOURS", "") or default)
        return v if v > 0 else default
    except ValueError:
        return default


def load_korea_auto(today: datetime.date, now: datetime.datetime, cache_path: str = None,
                    force: bool = False, ttl_hours: float = None, dry: bool = False) -> tuple:
    """data/idol_korea_auto.json 이 24시간 안에 갱신됐으면 네트워크 없이 재사용한다.

    반환: (events, report, cache_text | None)
    - cache_text 는 이번에 새로 수집해 파일을 써야 할 때만 문자열, 캐시 재사용이면 None.
    - 수집이 전부 실패하거나 결과가 비면 직전 캐시가 있을 때 그대로 쓴다(빈 파일로 덮지 않는다).
    """
    cache_path = cache_path or KOREA_AUTO_PATH
    if ttl_hours is None:
        ttl_hours = ttl_hours_from_env()
    doc = None
    try:
        with open(cache_path, encoding="utf-8") as fh:
            doc = json.load(fh)
    except Exception:  # noqa: BLE001 - 캐시가 없으면 새로 수집
        doc = None
    prev_events = _events_after(doc.get("events"), today) if isinstance(doc, dict) else []
    age = _cache_age_hours(doc, now) if isinstance(doc, dict) else None
    if (isinstance(doc, dict) and not force and age is not None and 0 <= age < ttl_hours
            and isinstance(doc.get("events"), list)):
        report = dict(doc.get("report") or {})
        report.update({"status": "cached", "age_hours": round(age, 1), "events_now": len(prev_events)})
        return prev_events, report, None

    def _fallback(status: str, error: str = ""):
        report = dict(doc.get("report") or {}) if isinstance(doc, dict) else {}
        report.update({"status": status, "events_now": len(prev_events)})
        if error:
            report["error"] = error
        return prev_events, report, None

    try:
        candidates, report = collect_all(today, now)
        events, stats = build_auto_events(candidates, today)
        # 손 큐레이션 정본과 겹치는 항목은 자동 수집 파일에도 남기지 않는다(정본이 우선).
        curated = _curated_korea_events(today)
        dup_curated = 0
        if curated and events:
            merged, cstats = merge_korea_auto_events(curated, events, today)
            dup_curated = int(cstats.get("korea_auto_dropped", 0))
            events = [e for e in merged if isinstance(e, dict) and e.get("koreaAuto")]
            stats["kept"] = len(events)
    except Exception as exc:  # noqa: BLE001 - 수집 실패 시 직전 캐시로 계속
        if isinstance(doc, dict) and isinstance(doc.get("events"), list):
            return _fallback("fallback", type(exc).__name__)
        raise

    for src, st in (report.get("sources") or {}).items():
        if isinstance(st, dict):
            st["accepted"] = int((stats.get("accepted") or {}).get(src, 0))
    report.update({
        "filtered_out": stats.get("filtered_out", 0),
        "past": stats.get("past", 0),
        "duplicates": stats.get("duplicates", 0),
        "duplicates_curated": dup_curated,
        "kept": stats.get("kept", 0),
    })
    if not events and prev_events:
        # 필터·API 이상으로 결과가 비면 직전 캐시를 유지한다(누적 자동 수집분을 잃지 않게).
        merged_report = dict(doc.get("report") or {}) if isinstance(doc, dict) else {}
        merged_report.update({"status": "fallback_empty", "events_now": len(prev_events)})
        return prev_events, merged_report, None
    report["status"] = "collected"
    report["events_now"] = len(events)
    out_doc = {
        "schema": 1,
        "name": "🇰🇷 한국 K-POP 공연 자동 수집",
        "generatedAt": now.isoformat(timespec="seconds"),
        "note": ("Ticketlink·NOL(인터파크)·NOL World·KSPO 올림픽공원·INSPIRE Arena 공식 공개 엔드포인트에서 "
                 "24시간마다 수집. 손 큐레이션 정본(data/idol_korea_events.json)과 별도 파일이며 병합 시 "
                 "티켓 ID·팀 별칭·날짜·회장으로 중복을 거른다. nook=false·region=korea(availability na)."),
        "sources": SOURCE_LABELS,
        "report": report,
        "events": events,
    }
    text = json.dumps(out_doc, ensure_ascii=False, indent=1) + "\n"
    return events, report, text
