"""idol-stay.html + 지연 로딩 카드 청크 합치기 헬퍼 (테스트 전용).

① 경량화(2026-12-27) 이후 idol-stay.html 에는 첫 화면 카드(40장)만 인라인으로 있고,
나머지 카드 HTML 은 data/idol_stay_events_chunk_XX.json 에 들어 있다.
카드 전체를 보던 기존 테스트는 full_idol_stay_html() 로 '인라인 페이지 + 청크 카드'를
이어 붙인 문자열을 읽는다(순서는 예전 전부-인라인 페이지와 같다).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def idol_stay_page() -> str:
    """idol-stay.html 원문(첫 화면 인라인 카드 40장 + 스켈레톤)."""
    return (ROOT / "idol-stay.html").read_text(encoding="utf-8")


def card_chunk_docs() -> list:
    """data/idol_stay_events_chunk_XX.json 문서들 (청크 번호 순)."""
    docs = []
    for path in sorted((ROOT / "data").glob("idol_stay_events_chunk_*.json")):
        docs.append(json.loads(path.read_text(encoding="utf-8")))
    return docs


def full_idol_stay_html() -> str:
    """인라인 페이지 + 청크 JSON 의 카드 HTML(목록 순서 그대로)."""
    page = idol_stay_page()
    parts = []
    for doc in card_chunk_docs():
        parts.extend(doc.get("html") or [])
    return page + "\n" + "\n".join(parts)


def card_index() -> dict:
    """#idol-card-index 인라인 JSON 색인."""
    m = re.search(r'<script type="application/json" id="idol-card-index">([\s\S]*?)</script>',
                  idol_stay_page())
    return json.loads(m.group(1).replace("<\\/", "</"))
