#!/usr/bin/env python3
"""오시스테(推しステ) 일본어 전용 HTML 변환 도우미.

2026-12-24 세나님 지시("일본 서비스니까 한국어는 지워. 일본어 전용으로")에 따라
KO/JA 쌍(data-ko / data-ja …)을 가진 HTML을 **일본어 전용 HTML**로 바꾼다.

- data-ko/data-ja → 요소 안 글자를 data-ja 값으로 바꾸고 두 속성을 지운다.
- data-ko-html/data-ja-html → 안 HTML을 data-ja-html 로 바꾸고 두 속성을 지운다.
- data-ko-href/data-ja-href → href 를 data-ja-href 로 바꾸고 두 속성을 지운다.
- data-aria-ko/ja · data-alt-ko/ja · data-ko-placeholder/ja · data-ko-alt/ja → 일본어 값으로 속성을 옮기고 지운다.
- data-ics-title-ko/ja · data-ics-loc-ko/ja · data-ics-desc-ko/ja → -ko 를 지우고 -ja 를 기본 이름으로 옮긴다.
- <html lang="ko"> → lang="ja", data-lang="ja".
- #lang-toggle 버튼은 통째로 뺀다.
- og:locale → ja_JP, og:locale:alternate 메타는 뺀다.
- <body data-title-ja data-desc-ja> 가 있으면 <title>·description·og:title·og:description·twitter:* 를 일본어 값으로 바꾸고 body 속성을 지운다.
- 표준 라이브러리만 쓴다(크레딧 0, CI 추가 설치 없음).
"""
from __future__ import annotations

import html as _html
import re
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
        "param", "source", "track", "wbr"}

HANGUL_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")
# 데이터 속성값·주석·스크립트 문자열까지 포함해 문서 전체에서 한글을 찾는다.
HANGUL_ANY_RE = re.compile(r"[\uac00-\ud7a3\u1100-\u11ff\u3130-\u318f]")


def has_hangul(text) -> bool:
    return bool(HANGUL_ANY_RE.search(text or ""))


def hangul_samples(text, limit: int = 20) -> list:
    """한글이 들어간 줄을 앞에서부터 최대 limit 개 돌려준다(검사·보고용)."""
    out = []
    for line in (text or "").splitlines():
        if HANGUL_ANY_RE.search(line):
            out.append(line.strip()[:200])
            if len(out) >= limit:
                break
    return out


def _esc_attr(v) -> str:
    return _html.escape(str(v if v is not None else ""), quote=True)


def _esc_text(v) -> str:
    return _html.escape(str(v if v is not None else ""), quote=False)


def _rebuild_tag(tag, attrs) -> str:
    parts = [tag]
    for k, v in attrs:
        if v is None:
            parts.append(k)
        else:
            parts.append('%s="%s"' % (k, _esc_attr(v)))
    return "<" + " ".join(parts) + ">"


class _JaConverter(HTMLParser):
    def __init__(self, title=None, desc=None):
        super().__init__(convert_charrefs=False)
        self.out = []
        self.title_ja = title
        self.desc_ja = desc
        self.skip_stack = []
        self.pending = None
        self.removed_buttons = 0
        self.stats = {"pairs": 0, "html_pairs": 0, "href": 0, "aria": 0, "alt": 0,
                      "placeholder": 0, "ics": 0}
        self._in_title = False
        self._title_buf = []

    @staticmethod
    def _get(attrs, name):
        for k, v in attrs:
            if k == name:
                return v
        return None

    @staticmethod
    def _drop(attrs, names):
        return [[k, v] for k, v in attrs if k not in names]

    @staticmethod
    def _set(attrs, name, value):
        done = False
        for a in attrs:
            if a[0] == name:
                a[1] = value
                done = True
        if not done:
            attrs.append([name, value])

    def handle_decl(self, decl):
        self.out.append("<!%s>" % decl)

    def handle_pi(self, data):
        self.out.append("<?%s>" % data)

    def handle_comment(self, data):
        self.out.append("<!--%s-->" % data)

    def handle_entityref(self, name):
        if self.pending is not None or self.skip_stack:
            return
        self.out.append("&%s;" % name)

    def handle_charref(self, name):
        if self.pending is not None or self.skip_stack:
            return
        self.out.append("&#%s;" % name)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs, self_closing=True)

    def handle_starttag(self, tag, attrs, self_closing=False):
        if self.skip_stack:
            if tag not in VOID:
                self.skip_stack.append(tag)
            return
        if self.pending is not None:
            return
        raw = self.get_starttag_text()
        a = [[k, v] for k, v in attrs]
        d = dict(attrs)
        changed = False

        if tag == "html":
            self._set(a, "lang", "ja")
            if "data-lang" in d:
                self._set(a, "data-lang", "ja")
            changed = True
        if tag == "meta":
            prop = d.get("property") or d.get("name") or ""
            if prop == "og:locale":
                self._set(a, "content", "ja_JP")
                changed = True
            elif prop == "og:locale:alternate":
                return
            if self.title_ja and prop in ("og:title", "twitter:title"):
                self._set(a, "content", self.title_ja)
                changed = True
            if self.desc_ja and prop in ("description", "og:description", "twitter:description"):
                self._set(a, "content", self.desc_ja)
                changed = True
        if tag == "button" and d.get("id") == "lang-toggle":
            self.skip_stack.append(tag)
            self.removed_buttons += 1
            return

        if "data-ko" in d and "data-ja" in d:
            a = self._drop(a, ("data-ko", "data-ja"))
            self.pending = {"tag": tag, "ja": d["data-ja"], "is_html": False}
            self.stats["pairs"] += 1
            changed = True
        if "data-ko-html" in d and "data-ja-html" in d:
            a = self._drop(a, ("data-ko-html", "data-ja-html"))
            self.pending = {"tag": tag, "ja": d["data-ja-html"], "is_html": True}
            self.stats["html_pairs"] += 1
            changed = True
        if "data-ko-href" in d and "data-ja-href" in d:
            self._set(a, "href", d["data-ja-href"])
            a = self._drop(a, ("data-ko-href", "data-ja-href"))
            self.stats["href"] += 1
            changed = True
        if "data-aria-ko" in d and "data-aria-ja" in d:
            self._set(a, "aria-label", d["data-aria-ja"])
            a = self._drop(a, ("data-aria-ko", "data-aria-ja"))
            self.stats["aria"] += 1
            changed = True
        if "data-alt-ko" in d and "data-alt-ja" in d:
            self._set(a, "alt", d["data-alt-ja"])
            a = self._drop(a, ("data-alt-ko", "data-alt-ja"))
            self.stats["alt"] += 1
            changed = True
        if "data-ko-placeholder" in d and "data-ja-placeholder" in d:
            self._set(a, "placeholder", d["data-ja-placeholder"])
            a = self._drop(a, ("data-ko-placeholder", "data-ja-placeholder"))
            self.stats["placeholder"] += 1
            changed = True
        if "data-ko-alt" in d and "data-ja-alt" in d:
            self._set(a, "alt", d["data-ja-alt"])
            a = self._drop(a, ("data-ko-alt", "data-ja-alt"))
            self.stats["alt"] += 1
            changed = True
        for base in ("data-ics-title", "data-ics-loc", "data-ics-desc"):
            ko = base + "-ko"
            ja = base + "-ja"
            if ko in d:
                a = self._drop(a, (ko,))
                changed = True
            if ja in d:
                new_a = []
                for k, v in a:
                    if k == ja:
                        new_a.append([base, v])
                    else:
                        new_a.append([k, v])
                a = new_a
                self.stats["ics"] += 1
                changed = True
        if tag == "body":
            if any(k in d for k in ("data-title-ko", "data-title-ja", "data-desc-ko", "data-desc-ja")):
                a = self._drop(a, ("data-title-ko", "data-title-ja", "data-desc-ko", "data-desc-ja"))
                changed = True
        if tag == "title":
            self._in_title = True
            self._title_buf = []

        if changed or self_closing:
            self.out.append(_rebuild_tag(tag, a))
        else:
            self.out.append(raw)

    def handle_data(self, data):
        if self.skip_stack:
            return
        if self.pending is not None:
            return
        if self._in_title:
            self._title_buf.append(data)
            return
        self.out.append(data)

    def handle_endtag(self, tag):
        if self.skip_stack:
            if self.skip_stack and self.skip_stack[-1] == tag:
                self.skip_stack.pop()
            return
        if self.pending is not None:
            p = self.pending
            if tag == p["tag"]:
                self.out.append(p["ja"] if p["is_html"] else _esc_text(p["ja"]))
                self.out.append("</%s>" % tag)
                self.pending = None
            return
        if tag == "title":
            self._in_title = False
            raw = "".join(self._title_buf)
            self.out.append(_esc_text(self.title_ja) if self.title_ja else raw)
            self.out.append("</title>")
            return
        self.out.append("</%s>" % tag)


def _body_attrs(html_text: str) -> dict:
    m = re.search(r"<body\b[^>]*>", html_text)
    if not m:
        return {}
    tag = m.group(0)
    out = {}
    for name in ("data-title-ja", "data-desc-ja", "data-title-ko", "data-desc-ko"):
        mm = re.search(r'%s="([^"]*)"' % name, tag)
        if mm:
            out[name] = _html.unescape(mm.group(1))
    return out


def convert(html_text: str, title=None, desc=None):
    """HTML → 일본어 전용 HTML. (변환된 html, 통계 dict) 를 돌려준다."""
    ba = _body_attrs(html_text)
    if title is None and ba.get("data-title-ja"):
        title = ba["data-title-ja"]
    if desc is None and ba.get("data-desc-ja"):
        desc = ba["data-desc-ja"]
    c = _JaConverter(title=title, desc=desc)
    c.feed(html_text)
    c.close()
    stats = dict(c.stats)
    stats["removed_buttons"] = c.removed_buttons
    return "".join(c.out), stats


def to_ja(html_text: str, title=None, desc=None) -> str:
    return convert(html_text, title=title, desc=desc)[0]
