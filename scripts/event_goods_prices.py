# -*- coding: utf-8 -*-
"""공연별 공식 티켓·상세 페이지 텍스트에서 물판·체키·특전권·굿즈 가격만 뽑는다.

원칙 (2026-12-27 세나님 지시: "공식 티켓페이지 물판 체키 가격 텍스트 자동 추출")
  - 실제 공식 페이지 본문에 **적힌 금액·품목만** 옮긴다. 추정·평균가 생성 금지.
  - 일반 입장권(前売·当日·VIP·S席·A席·1D·ドリンク代·優先入場 등)과 헷갈리지 않게,
    같은 줄(또는 바로 다음 줄의 머리)에서 물판·특전 키워드와 가격이 붙어 있는 것만 뽑는다.
  - 티켓 줄(チケット·前売·当日券·優先入場·観覧券·VIP·整理番号·入場·1D·ドリンク …)은
    물판 키워드가 섞여 있어도(예: "Sチケット ¥8,000(囲みチェキ付き)") 통째로 버린다.
  - 애매한 문장은 버린다 — **정확도 우선(거짓 가격 0건)**.
  - 표시 라벨은 KO/JA 쌍을 미리 정해 둔 사전(_ITEM_PATTERNS)에서만 고른다 —
    KO 화면에 일본어가, JA 화면에 한글이 새지 않게.

이 모듈은 순수 파이썬(네트워크 없음)이라 단위 테스트·오프라인 재현이 쉽다.
"""
from __future__ import annotations

import html
import re
import unicodedata

# 물판·체키·특전·굿즈 품목 사전 — (정규식, labelJa, labelKo). 위에서부터 우선(구체적 → 일반).
# 라벨은 canonical 표기만 쓴다(원문의 장식·수식어는 옮기지 않는다).
_ITEM_PATTERNS = (
    (r"ペアチェキ券|ペアチェキ", "ペアチェキ券", "2샷 체키권"),
    (r"ランダムチェキ", "ランダムチェキ", "랜덤 체키"),
    (r"ツーショットチェキ|2ショットチェキ", "ツーショットチェキ", "2샷 체키"),
    (r"ユニットチェキ", "ユニットチェキ", "유닛 체키"),
    (r"デジタルチェキ|デジショ", "デジショ", "디지쇼"),
    (r"チェキ撮影", "チェキ撮影", "체키 촬영"),
    (r"チェキチケット|チェキ券", "チェキ券", "체키권"),
    (r"チェキ会", "チェキ会", "체키회"),
    (r"チェキ", "チェキ", "체키"),
    (r"写メ券", "写メ券", "셀카권"),
    (r"写メ", "写メ", "셀카"),
    (r"特典券", "特典券", "특전권"),
    (r"撮影チケット|撮影パス", "撮影チケット", "촬영 티켓"),
    (r"撮影券", "撮影券", "촬영권"),
    (r"動画券", "動画券", "영상권"),
    (r"グループ写真券", "グループ写真券", "그룹 사진권"),
    (r"写真券", "写真券", "사진권"),
    (r"サイン券", "サイン券", "사인권"),
    (r"トーク券", "トーク券", "토크권"),
    (r"ツーショット|2ショット", "ツーショット", "2샷"),
    (r"ブロマイド", "ブロマイド", "브로마이드"),
    (r"生写真", "生写真", "생사진"),
    (r"アクリルスタンド", "アクリルスタンド", "아크릴 스탠드"),
    (r"アクスタ", "アクスタ", "아크릴 스탠드"),
    (r"アクキー", "アクキー", "아크릴 키홀더"),
    (r"Tシャツ", "Tシャツ", "T셔츠"),
    (r"タオル", "タオル", "타월"),
    (r"キーホルダー", "キーホルダー", "키홀더"),
    (r"缶バッジ", "缶バッジ", "캔 배지"),
    (r"ステッカー", "ステッカー", "스티커"),
    (r"ポストカード", "ポストカード", "엽서"),
    (r"クリアファイル", "クリアファイル", "클리어 파일"),
    (r"トレーディングカード|トレカ", "トレカ", "트레이딩 카드"),
    (r"ペンライト", "ペンライト", "펜라이트"),
    (r"うちわ|団扇", "うちわ", "우치와"),
    (r"トートバッグ", "トートバッグ", "토트백"),
    (r"色紙", "色紙", "색지"),
    (r"パンフレット", "パンフレット", "팜플렛"),
)

# 2026-12-27 실측(TicketDive·LivePocket·TIGET·라이브하우스 상세)에서 확인한 오탐 차단 규칙.
# 티켓·입장권·음료 문맥이 한 줄에 보이면 그 줄은 통째로 버린다.
# (물판 품목 토큰은 마스킹한 뒤 검사하므로 "撮影チケット" 하나만 있는 줄은 통과한다)
_TICKET_CONTEXT_RE = re.compile(
    r"チケット"                      # Sチケット·通しチケット·優先チケット …
    r"|前売"                         # 前売 ¥3,000
    r"|当日券"
    r"|当日\s*[+¥0-9]"               # 当日+500円 · 当日 3,000円 (단, ※当日販売 는 통과)
    r"|\+\s*当日"
    r"|一般(?!票)"
    r"|優先"                         # 優先入場·優先エリア·優先チケット …
    r"|観覧券|VIP|整理番号|入場|通し|学生"
    r"|1D(?!\w)|1ドリンク|1Drink|2Drink|ドリンク|Drink"
    r"|通常会|通常\s*[¥0-9]"
    r"|(?:SS|S|A|B|C|BD|特等|カメラ|指定|自由|前方|後方)席"
    r"|前方エリア|後方エリア|前方\s*[¥0-9]|後方\s*[¥0-9]"
    r"|以上|以下|相当|割引|OFF"
)

# 가격: ¥1,000 / 1,000円 (NFKC 정규화 뒤). 3자리 이상 숫자만 — 0円·無料는 잡지 않는다.
_PRICE_RE = re.compile(r"¥\s*([0-9][0-9,]{2,6})|([0-9][0-9,]{2,6})\s*円")
_PRICE_MIN, _PRICE_MAX = 100, 50000

# 라벨 줄(〈特典券〉) + 다음 줄 가격(1,000円/1枚) 짝짓기용 장식 문자
_DECOR_RE = re.compile(r"[\s\u3000〈〉<>【】\[\]▼▽▲△■□●○◆◇★☆※・\-－—:：]{1,}")
# 다음 줄 가격 머리: "1,000円/1枚" · "料金:1枚4,400円(税込)" · "¥500"
_PRICE_LINE_HEAD_RE = re.compile(
    r"^\s*(?:[【\[]?料金[】\]]?\s*[:：]?\s*|価格\s*[:：]?\s*)?"
    r"(?:[0-9]+\s*(?:枚|個|本|セット|回)\s*)?"
    r"(?:¥\s*[0-9]|[0-9][0-9,]{2,6}\s*円)"
)
_CIRCLED_RE = re.compile(r"^[①-⑳㉑-㉚⑴-⒇⒈-⒛]")
_PAREN_RE = re.compile(r"[(（][^)）]{0,12}[)）]")


def normalize_text(value) -> str:
    """NFKC(전각 숫자·￥·＆ 등을 반각으로) + 줄바꿈 통일."""
    s = unicodedata.normalize("NFKC", str(value or ""))
    return s.replace("\r\n", "\n").replace("\r", "\n")


def html_to_text(fragment: str) -> str:
    """HTML 조각 → 줄 구조를 살린 평문(태그 제거·엔티티 해제·NFKC)."""
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragment or "", flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</(?:p|div|li|h\d|tr|td|th|section|article|dd|dt|ul|ol|table|blockquote|header|footer)\s*>",
               "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    return normalize_text(s)


def _find_items(line: str):
    """줄 안의 물판 품목 토큰 매치 — 긴 토큰 우선, 겹치면 버린다. (start, end, ja, ko)"""
    hits = []
    for pat, ja, ko in _ITEM_PATTERNS:
        for m in re.finditer(pat, line):
            hits.append((m.start(), m.end(), ja, ko))
    hits.sort(key=lambda x: (-(x[1] - x[0]), x[0]))
    kept = []
    for h in hits:
        if any(not (h[1] <= k[0] or h[0] >= k[1]) for k in kept):
            continue
        kept.append(h)
    kept.sort(key=lambda x: x[0])
    return kept


def _mask_items(line: str, items) -> str:
    chars = list(line)
    for st, en, _ja, _ko in items:
        for i in range(st, min(en, len(chars))):
            chars[i] = " "
    return "".join(chars)


def _prices_in(line: str):
    out = []
    for m in _PRICE_RE.finditer(line):
        raw = (m.group(1) or m.group(2) or "").replace(",", "")
        try:
            val = int(raw)
        except ValueError:
            continue
        if val < _PRICE_MIN or val > _PRICE_MAX:
            continue
        out.append((m.start(), m.end(), val))
    return out


def _pick_item(items, pos: int):
    """가격 위치(pos)와 가장 가까운 품목 토큰 — 앞쪽 우선."""
    before = [h for h in items if h[1] <= pos]
    if before:
        return before[-1]
    after = [h for h in items if h[0] >= pos]
    return after[0] if after else None


def _is_heading_line(line: str, items) -> bool:
    """가격 없이 품목만 있는 짧은 머리줄인지 — 예: "〈特典券〉" "生誕限定デコチェキ"."""
    if not items:
        return False
    if any(ch.isdigit() for ch in _PAREN_RE.sub("", line)):
        return False
    bare = _DECOR_RE.sub("", line)
    if not bare or len(bare) > 24:
        return False
    covered = sum(en - st for st, en, _ja, _ko in items)
    # 머리줄이 품목 이름(수식어 몇 글자 이내)만으로 이뤄졌는지
    return len(bare) - covered <= 8


def extract_goods_prices(text) -> list[dict]:
    """평문에서 물판·체키 가격을 뽑는다 → [{labelJa, labelKo, priceJpy}, …] (등장 순서·중복 제거)."""
    src = normalize_text(text)
    lines = [ln.strip() for ln in src.split("\n")]
    out = []
    seen = set()
    used_price_line = set()

    def _add(item, price):
        key = (item[2], item[3], price)
        if key in seen:
            return
        seen.add(key)
        out.append({"labelJa": item[2], "labelKo": item[3], "priceJpy": price})

    for idx, line in enumerate(lines):
        if not line or idx in used_price_line:
            continue
        items = _find_items(line)
        prices = _prices_in(line)
        if items and prices:
            masked = _mask_items(line, items)
            if _TICKET_CONTEXT_RE.search(masked):
                continue
            for pst, _pen, val in prices:
                item = _pick_item(items, pst)
                if item is not None:
                    _add(item, val)
            continue
        if items and not prices and _is_heading_line(line, items):
            masked = _mask_items(line, items)
            if _TICKET_CONTEXT_RE.search(masked):
                continue
            # 다음 비어 있지 않은 줄이 가격으로 시작하면 그 품목의 가격으로 짝짓는다.
            j = idx + 1
            while j < len(lines) and not lines[j]:
                j += 1
            if j >= len(lines):
                continue
            nxt = lines[j]
            if not _PRICE_LINE_HEAD_RE.match(nxt) or _CIRCLED_RE.match(nxt):
                continue
            nprices = _prices_in(nxt)
            if not nprices or nprices[0][0] > 12:
                continue
            nitems = _find_items(nxt)
            nmasked = _mask_items(nxt, nitems) if nitems else nxt
            if _TICKET_CONTEXT_RE.search(nmasked):
                continue
            item = items[0]
            for _pst, _pen, val in nprices:
                _add(item, val)
            used_price_line.add(j)
    return out


def extract_goods_from_html(fragment: str) -> list[dict]:
    """HTML 조각에서 추출 — 줄 구조(block 태그·<br>)를 살려 평문으로 만든 뒤 파싱."""
    return extract_goods_prices(html_to_text(fragment))


def merge_goods(existing, new_items, source_url: str = "") -> list[dict]:
    """이벤트 goodsPrices 병합 — 같은 (labelJa, priceJpy) 중복은 버리고 sourceUrl 을 붙인다."""
    out = []
    seen = set()
    for it in list(existing or []) + list(new_items or []):
        if not isinstance(it, dict):
            continue
        ja = str(it.get("labelJa") or "").strip()
        ko = str(it.get("labelKo") or "").strip()
        try:
            price = int(it.get("priceJpy"))
        except (TypeError, ValueError):
            continue
        if not ja or not ko or price <= 0:
            continue
        key = (ja, price)
        if key in seen:
            continue
        seen.add(key)
        row = {"labelJa": ja, "labelKo": ko, "priceJpy": price}
        url = str(it.get("sourceUrl") or source_url or "").strip()
        if url:
            row["sourceUrl"] = url
        out.append(row)
    return out


def attach_goods(ev: dict, items, source_url: str = "") -> int:
    """이벤트 dict 에 goodsPrices 를 붙인다(이미 있으면 병합). 붙인 뒤 개수 반환."""
    merged = merge_goods(ev.get("goodsPrices"), items, source_url=source_url)
    if merged:
        ev["goodsPrices"] = merged
    return len(merged)


def build_goods_doc(events: list, now, published_events: list | None = None) -> tuple[dict, str]:
    """공개 요약 JSON(data/event_goods_prices.json) — 이벤트별 추출 결과·출처 URL·개수."""
    rows = {}
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        gp = ev.get("goodsPrices")
        if not isinstance(gp, list) or not gp:
            continue
        rows[str(ev.get("id") or "")] = {
            "artist": str(ev.get("artist") or ""),
            "start": str(ev.get("start") or ""),
            "sourceUrl": str(gp[0].get("sourceUrl") or ""),
            "items": [dict(x) for x in gp if isinstance(x, dict)],
        }
    doc = {
        "schema": 1,
        "updatedAt": now.isoformat(timespec="seconds") if hasattr(now, "isoformat") else str(now),
        "note": "공연별 공식 티켓·상세 페이지 본문에 실제로 적힌 물판·체키·특전권 가격만 추출한 값. 추정·평균가 없음. 현장에서 변동될 수 있음.",
        "count": len(rows),
        "events": rows,
    }
    import json
    return doc, json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
