#!/usr/bin/env python3
"""오시스테 `data/team_videos.json` 대표곡 MV 수집기 (재실행 가능).

`data/idol_team_profiles.json` 중 `links.youtube`(공식 채널)가 있는데 아직
`data/team_videos.json`에 없는 팀을 대상으로, 그 공식 채널의 영상 탭을 읽어
대표곡 영상 후보를 고르고 YouTube oEmbed(HTTP 200)로 title/author 를 검증한 뒤
캐시에 쌓는다. `--merge` 로 캐시 결과를 `data/team_videos.json` 에 병합한다.

원칙
- 기존 `team_videos.json` 항목은 절대 덮어쓰지 않는다.
- teamKey = sync_idol_stay.py 의 `_norm_name`, name = idol_teams.json 의 name.
- 후보는 프로필 links.youtube 의 공식 채널(채널ID·핸들 일치)에서만.
- MV > LIVE > Lyric > Image Movie > 공식 곡 영상 순, Shorts·토크·티저·예고 제외.
- oEmbed 200 + 채널 일치 + 제목 일치만 채택.
- YouTube 요청은 순차 + 짧은 딜레이, 429/5xx 는 백오프 후 재시도.

사용
  python3 scripts/collect_team_videos.py --cache /path/cache.json --time-budget 240
  python3 scripts/collect_team_videos.py --cache /path/cache.json --merge
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROFILES = DATA / "idol_team_profiles.json"
TEAMS = DATA / "idol_teams.json"
VIDEOS = DATA / "team_videos.json"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120 Safari/537.36")
HEADERS = {"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"}

MAX_DURATION_SEC = 30 * 60
MIN_DURATION_SEC = 70  # 이하면 Shorts 로 본다


def _norm_name(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def nfkc(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "")
    return re.sub(r"\s+", " ", s).strip()


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


# --------------------------------------------------------------------------- HTTP
class FetchError(Exception):
    def __init__(self, msg: str, status=None):
        super().__init__(msg)
        self.status = status


def http_get(url: str, timeout: int = 30, retries: int = 3):
    """순차 GET. 429/5xx 는 백오프 후 재시도. (status, text) 반환."""
    last = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers=HEADERS)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                charset = r.headers.get_content_charset() or "utf-8"
                return r.status, r.read().decode(charset, "replace")
        except urllib.error.HTTPError as e:
            last = FetchError(f"http {e.code}", e.code)
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(8 + attempt * 12 + random.random() * 3)
                continue
            raise last
        except Exception as e:  # noqa: BLE001
            last = FetchError(f"error {type(e).__name__}: {str(e)[:120]}")
            time.sleep(3 + attempt * 4)
    raise last


def oembed(video_id: str):
    url = ("https://www.youtube.com/oembed?url="
           + urllib.parse.quote("https://www.youtube.com/watch?v=" + video_id, safe="")
           + "&format=json")
    try:
        st, body = http_get(url, timeout=25, retries=2)
        return st, json.loads(body)
    except FetchError as e:
        if e.status:
            return e.status, {"error": str(e)}
        return 0, {"error": str(e)}
    except Exception as e:  # noqa: BLE001
        return 0, {"error": str(e)[:200]}


# --------------------------------------------------------------------------- parse
def _walk(o, key):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            else:
                yield from _walk(v, key)
    elif isinstance(o, list):
        for x in o:
            yield from _walk(x, key)


def _initial_data(html: str):
    m = re.search(r"var ytInitialData\s*=\s*(\{.*?\});</script>", html, re.S)
    if not m:
        m = re.search(r'window\["ytInitialData"\]\s*=\s*(\{.*?\});', html, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except Exception:  # noqa: BLE001
        return None


def parse_duration(text) -> int | None:
    if not text:
        return None
    t = nfkc(str(text))
    m = re.search(r"(\d+(?::\d+){1,2})", t)
    if m:
        parts = [int(x) for x in m.group(1).split(":")]
        sec = 0
        for p in parts:
            sec = sec * 60 + p
        return sec
    m = re.search(r"(\d+)\s*秒", t)
    if m:
        return int(m.group(1))
    return None


def parse_views(text) -> int:
    if not text:
        return 0
    t = nfkc(str(text)).replace(",", "")
    m = re.search(r"([\d.]+)\s*(万|億|[KkMm])?", t)
    if not m:
        return 0
    try:
        v = float(m.group(1))
    except ValueError:
        return 0
    unit = m.group(2)
    mult = {"万": 10_000, "億": 100_000_000, "k": 1_000, "K": 1_000, "m": 1_000_000, "M": 1_000_000}.get(unit, 1)
    return int(v * mult)


def parse_channel_page(html: str):
    """채널 /videos 페이지에서 채널 정보와 영상 목록(최대 ~30개)을 뽑는다."""
    data = _initial_data(html)
    meta = {"channelId": None, "title": None, "handle": None, "description": "", "keywords": ""}
    videos = []
    if data:
        cmr = (data.get("metadata") or {}).get("channelMetadataRenderer") or {}
        if cmr:
            meta["channelId"] = cmr.get("externalId") or meta["channelId"]
            meta["title"] = cmr.get("title") or meta["title"]
            meta["description"] = cmr.get("description") or ""
            meta["keywords"] = cmr.get("keywords") or ""
            vanity = cmr.get("vanityChannelUrl") or ""
            m = re.search(r"/@([^/?#]+)", vanity)
            if m:
                meta["handle"] = urllib.parse.unquote(m.group(1))
        # lockupViewModel (신형 /videos 탭)
        for lv in _walk(data, "lockupViewModel"):
            vid = lv.get("contentId")
            if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", vid):
                continue
            md = ((lv.get("metadata") or {}).get("lockupMetadataViewModel") or {})
            title = ((md.get("title") or {}).get("content")) or ""
            dur = None
            for badge in _walk(lv.get("contentImage"), "thumbnailBadgeViewModel"):
                b = badge.get("text")
                if b and re.search(r"\d", str(b)):
                    d = parse_duration(b)
                    if d is not None:
                        dur = d
                        break
            views = 0
            for cm in _walk(md.get("metadata"), "contentMetadataViewModel"):
                for row in cm.get("metadataRows") or []:
                    parts = row.get("metadataParts") or []
                    if parts:
                        t0 = parts[0].get("text") or {}
                        a = t0.get("accessibilityLabel") or ""
                        c0 = str(t0.get("content") or "")
                        if any(k in a for k in ("視聴", "views", "조회", "회")):
                            views = parse_views(a)
                        elif re.fullmatch(r"[\d.,]+\s*(万|億|[KkMm])?", nfkc(c0)):
                            views = parse_views(c0)
                        if views:
                            break
                if views:
                    break
            is_short = False
            for acc in _walk(lv.get("contentImage"), "accessibilityContext"):
                if isinstance(acc, dict) and "ショート" in str(acc.get("label") or ""):
                    is_short = True
            if dur is not None and dur <= 60:
                is_short = True
            if not is_short:
                videos.append({"videoId": vid, "title": nfkc(title), "duration": dur,
                               "views": views, "source": "videos"})
        # 구형 videoRenderer
        for vr in _walk(data, "videoRenderer"):
            vid = vr.get("videoId")
            if not vid:
                continue
            title = "".join(r.get("text", "") for r in ((vr.get("title") or {}).get("runs") or [])) or \
                    (vr.get("title") or {}).get("simpleText") or ""
            dtext = (vr.get("lengthText") or {}).get("simpleText") or ""
            acc = (((vr.get("title") or {}).get("accessibility") or {}).get("accessibilityData") or {}).get("label") or ""
            if "ショート" in acc:
                continue
            dur = parse_duration(dtext)
            if dur is not None and dur <= 60:
                continue
            views = parse_views((vr.get("viewCountText") or {}).get("simpleText") or "")
            videos.append({"videoId": vid, "title": nfkc(title), "duration": dur,
                           "views": views, "source": "videos"})
    # fallback meta from html
    if not meta["channelId"]:
        m = re.search(r'<meta property="og:url" content="https://www\.youtube\.com/channel/(UC[\w-]{22})"', html)
        if m:
            meta["channelId"] = m.group(1)
    if not meta["title"]:
        m = re.search(r'<meta property="og:title" content="([^"]*)"', html)
        if m:
            meta["title"] = m.group(1)
    return meta, videos


def parse_search_page(html: str, channel_id: str | None):
    data = _initial_data(html)
    out = []
    if not data:
        return out
    for vr in _walk(data, "videoRenderer"):
        vid = vr.get("videoId")
        if not vid:
            continue
        acc = (((vr.get("title") or {}).get("accessibility") or {}).get("accessibilityData") or {}).get("label") or ""
        if "ショート" in acc:
            continue
        owner = None
        ne = vr.get("navigationEndpoint") or {}
        owner = ((ne.get("browseEndpoint") or {}).get("browseId"))
        if channel_id and owner and owner != channel_id:
            continue
        title = "".join(r.get("text", "") for r in ((vr.get("title") or {}).get("runs") or [])) or \
                (vr.get("title") or {}).get("simpleText") or ""
        dtext = (vr.get("lengthText") or {}).get("simpleText") or ""
        dur = parse_duration(dtext)
        if dur is not None and dur <= 60:
            continue
        vtext = (vr.get("viewCountText") or {}).get("simpleText") or \
                (vr.get("shortViewCountText") or {}).get("simpleText") or ""
        out.append({"videoId": vid, "title": nfkc(title), "duration": dur,
                    "views": parse_views(vtext), "source": "search"})
    return out


# --------------------------------------------------------------------------- classify
EXCLUDE_PATTERNS = [
    r"(?<![a-z])shorts?(?![a-z])", r"ショート動画", r"ショート", r"ティザー", r"teaser", r"trailer", r"トレーラー",
    r"予告", r"告知", r"予約", r"発売", r"リリース記念", r"カウントダウン", r"公開記念", r"プレミア公開",
    r"(?<![a-z])cm(?![a-z])", r"コマーシャル", r"tvc", r"トーク", r"雑談", r"ラジオ", r"生配信", r"ライブ配信",
    r"配信切り抜き", r"切り抜き", r"メイキング", r"making", r"オフショット", r"vlog", r"ブログ", r"密着",
    r"ドキュメンタリー", r"インタビュー", r"対談", r"会見", r"お知らせ", r"ニュース", r"アナウンス",
    r"挨拶", r"自己紹介", r"メンバー紹介", r"稽古", r"リハーサル", r"オフ会", r"物販", r"チェキ",
    r"検証", r"やってみた", r"チャレンジ", r"グルメ", r"料理", r"旅行", r"クイズ", r"ゲーム",
    r"ミーティング", r"会議", r"生放送", r"アフタートーク", r"振り返り", r"ダイジェスト",
    r"メイキング映像", r"練習", r"レッスン", r"歌ってみた", r"踊ってみた", r"コラボ", r"生誕祭.*(?:告知|予告)",
    r"リクエスト", r"アンケート", r"スケジュール", r"出演情報", r"新体制", r"オーディション", r"募集",
    r"舞台裏", r"楽屋", r"打ち上げ", r"反省会", r"座談会", r"読み合わせ", r"台本",
    # reaction / behind / vlog / practice / episode / CF 등 곡 영상이 아닌 것
    r"reaction", r"リアクション", r"리액션", r"behind", r"ビハインド", r"비하인드",
    r"self[\s-]?filmed", r"セルフ(?:撮影|フィルム)", r"self[\s-]?(?:cam|camera)",
    r"dance\s*practice", r"ダンスプラクティス", r"안무\s*연습", r"춤\s*연습", r"choreography", r"振付", r"안무",
    r"브이로그", r"에피소드", r"episode", r"(?<![a-z])log(?![a-z])",
    r"리캡", r"recap", r"정리\s*영상", r"모음\.zip", r"ng컷", r"다시\s*추기", r"인증샷",
    r"cover", r"カバー", r"커버", r"チーム紹介", r"팬미팅", r"fan[\s-]?meeting", r"ファンミ",
    r"ショーケース", r"showcase", r"발표회", r"수료", r"キャンペーン", r"campaign", r"特設サイト",
    r"ニュース映像", r"报道", r"보도", r"プレス", r"press",
    r"countdown", r"medley", r"メドレー", r"메들리", r"-ehind", r"original\s*song", r"original\s*:",
    # 제작 비하인드·코멘터리·직캠·굿즈 등
    r"sketch", r"commentary", r"코멘터리", r"コメンタリー", r"meeting",
    r"[【\[]\s*(?:highlight|ハイライト)", r"하이라이트\s*\]", r"highlight\s*clip",
    r"まとめ", r"総集編", r"裏側", r"チラ見せ", r"グッズ", r"開封", r"들여다보기", r"촬영", r"撮影",
    r"recording", r"레코딩", r"직캠", r"fancam", r"fan\s*cam", r"릴레이", r"relay",
    r"(?<![a-z])practice(?![a-z])", r"documentary", r"記念ムービー", r"기념\s*영상", r"팬송",
    r"anniversary\s*movie", r"ビハインド", r"비하인드", r"메이킹", r"オフショット", r"자체제작",
    r"音量注意", r"マニア向け", r"サウンド", r"イヤモニ", r"機材", r"ステージデビュー", r"デビューの瞬間",
    r"自作mv", r"coming\s*soon", r"컴백합니다", r"컴백",
    r"digest", r"クロスフェード", r"試聴", r"off\s*vocal", r"オフボーカル", r"(?<![a-z])demo(?![a-z])",
    r"発表", r"サプライズ", r"驚愕",
    r"バラエティ", r"学力テスト", r"合宿", r"運動会", r"学科試験", r"旅行記", r"歌い方解説", r"解説",
]

_MV_RE = re.compile(
    r"(?<![a-z])mv(?![a-z])|m\s*/\s*v|music\s*video|ミュージックビデオ|ミュージック・ビデオ|official\s*video|"
    r"promotion\s*video|promo\s*video|(?<![a-z])p\.?v\.?(?![a-z])|公式映像|musicvideo")
_LIVE_RE = re.compile(
    r"(?<![a-z])live(?![a-z])|ライブ|ワンマン|concert|music\s*fes|フェス|公演|anniversary|アニバーサリー|"
    r"one\s*man|周年")
_LYRIC_RE = re.compile(r"lyric|リリック|歌詞|lyrics")
_IMAGE_RE = re.compile(r"image\s*movie|imagemovie|イメージムービー|イメージ映像|short\s*film|ショートフィルム")


def classify(title: str):
    """제목으로 videoKind 분류. 제외 대상이면 None."""
    t = unicodedata.normalize("NFKC", title or "").lower()
    for pat in EXCLUDE_PATTERNS:
        if re.search(pat, t):
            return None
    has_mv = bool(_MV_RE.search(t))
    has_live = bool(_LIVE_RE.search(t))
    has_lyric = bool(_LYRIC_RE.search(t))
    has_image = bool(_IMAGE_RE.search(t))
    if has_mv and has_live:
        return "official_live_mv"
    if has_mv:
        return "official_mv"
    if has_live:
        return "official_live"
    if has_lyric:
        return "official_lyric_video"
    if has_image:
        return "official_image_movie"
    return "official_song_video"


RANK = {
    "official_mv": 1,
    "official_live_mv": 2,
    "official_live": 3,
    "official_lyric_video": 4,
    "official_image_movie": 5,
    "official_song_video": 6,
}


def title_has_team(name: str, title: str) -> bool:
    a = nfkc(name).lower()
    b = nfkc(title).lower()
    if a and a in b:
        return True
    na, nb = _norm_name(name), _norm_name(title)
    if na and na in nb:
        return True
    # 공백·기호 차이 보정: 이름의 핵심 토큰(2자+)이 제목에 있으면 인정
    for tok in re.split(r"[\s・·/／:：!！?？\-－—&＆×*#]+", nfkc(name)):
        nt = _norm_name(tok)
        if len(nt) >= 3 and nt in nb:
            return True
    return False


def score_candidate(name: str, c: dict):
    """(rank, title_has_team, views) 낮을수록 좋음. 자격 없으면 None."""
    kind = classify(c["title"])
    if not kind:
        return None
    dur = c.get("duration")
    if dur is not None and (dur < MIN_DURATION_SEC or dur > MAX_DURATION_SEC):
        return None
    tht = title_has_team(name, c["title"])
    # 분류 키워드 없는 일반 영상(official_song_video)은 팀 이름이 제목에 있어야만 채택
    if kind == "official_song_video" and not tht:
        return None
    return (RANK[kind], 0 if tht else 1, -c.get("views", 0))


def pick_best(name: str, videos: list):
    scored = []
    for c in videos:
        s = score_candidate(name, c)
        if s is not None:
            scored.append((s, c))
    if not scored:
        return None, None
    scored.sort(key=lambda x: x[0])
    s, c = scored[0]
    return c, classify(c["title"])


# --------------------------------------------------------------------------- targets
def load_targets():
    profiles = json.loads(PROFILES.read_text(encoding="utf-8")).get("teams") or []
    teams = json.loads(TEAMS.read_text(encoding="utf-8")).get("teams") or []
    videos = json.loads(VIDEOS.read_text(encoding="utf-8")).get("teams") or []
    by_norm = {_norm_name(t["name"]): t["name"] for t in teams}
    have = {v["teamKey"] for v in videos}
    targets, skipped = [], []
    for p in profiles:
        yt = ((p.get("links") or {}).get("youtube") or "").strip()
        if not yt:
            continue
        key = _norm_name(p["name"])
        if key in have:
            continue
        official_name = by_norm.get(key)
        if not official_name:
            skipped.append({"name": p["name"], "teamKey": key, "reason": "not_in_idol_teams", "youtube": yt})
            continue
        targets.append({"name": official_name, "teamKey": key, "youtube": yt})
    return targets, skipped


def channel_videos_url(profile_yt: str) -> str:
    """프로필의 links.youtube → 채널 /videos URL."""
    u = profile_yt.strip()
    if not re.match(r"^https?://", u):
        u = "https://" + u
    pu = urllib.parse.urlsplit(u)
    path = urllib.parse.unquote(pu.path).rstrip("/")
    if path.endswith("/videos"):
        path = path[: -len("/videos")]
    return f"https://www.youtube.com{urllib.parse.quote(path)}/videos"


def channel_search_url(channel_id: str, query: str) -> str:
    return (f"https://www.youtube.com/channel/{channel_id}/search?query="
            + urllib.parse.quote(query))


def oembed_channel_match(o: dict, channel_id: str | None, handle: str | None) -> bool:
    aurl = (o.get("author_url") or "").strip()
    if not aurl:
        return False
    if channel_id and channel_id in aurl:
        return True
    m = re.search(r"youtube\.com/@([^/?#]+)", aurl)
    if m and handle:
        return urllib.parse.unquote(m.group(1)).lower() == handle.lower()
    return False


def title_equal(a: str, b: str) -> bool:
    na, nb = nfkc(a), nfkc(b)
    if na == nb or na.replace(" ", "") == nb.replace(" ", ""):
        return True
    # 표시 언어 차이(예: 五月雨 (Samidare) vs Samidare)를 허용한다.
    ca, cb = na.replace(" ", "").lower(), nb.replace(" ", "").lower()
    if ca in cb or cb in ca:
        return True
    return difflib.SequenceMatcher(None, ca, cb).ratio() >= 0.72


# --------------------------------------------------------------------------- process
SEARCH_ROUNDS = ["MV", "ミュージックビデオ", "LIVE"]


def looks_like_team(name: str, channel_title: str | None, handle: str | None,
                    description: str | None = None, keywords: str | None = None) -> bool:
    """채널 이름·핸들·소개·키워드에 팀 이름이 있으면 이 팀의 공식 채널로 본다."""
    nt = _norm_name(name)
    ct = _norm_name(channel_title or "")
    h = _norm_name(handle or "")
    cd = _norm_name((description or "")[:400])
    kw = _norm_name((keywords or "")[:600])
    if not nt:
        return False
    if nt in ct or (ct and ct in nt):
        return True
    if nt in h:
        return True
    if nt in cd or nt in kw:
        return True
    for tok in re.split(r"[\s・·/／:：!！?？\-－—&＆×*#☆♡。]+", nfkc(name)):
        tn = _norm_name(tok)
        if len(tn) >= 3 and (tn in ct or tn in h or tn in cd or tn in kw):
            return True
    return False


def shared_channel_ids(cache: dict) -> set:
    """여러 팀 프로필이 같은 채널을 가리키는 공용 채널 ID 집합."""
    from collections import defaultdict
    d = defaultdict(set)
    for k, cid in (cache.get("channelByKey") or {}).items():
        if cid:
            d[cid].add(k)
    for k, e in (cache.get("byKey") or {}).items():
        if e.get("channelId"):
            d[e["channelId"]].add(e.get("teamKey") or k)
    try:
        for r in (json.loads(VIDEOS.read_text(encoding="utf-8")).get("teams") or []):
            if r.get("channelId"):
                d[r["channelId"]].add(r["teamKey"])
    except Exception:  # noqa: BLE001
        pass
    return {cid for cid, s in d.items() if len(s) > 1}


def process_team(t: dict, cache: dict, sleep_s: float = 0.35) -> dict:
    """1팀 처리 → 캐시 항목 dict. fetch/select/oembed 까지 한 번에."""
    key = t["teamKey"]
    name = t["name"]
    yt = t["youtube"]
    entry = {
        "name": name, "teamKey": key, "profileYoutube": yt,
        "status": "error", "reason": None, "tried": [],
        "channelId": None, "channelTitle": None, "handle": None,
        "record": None, "candidates": [], "at": now_iso(),
    }
    url = channel_videos_url(yt)
    try:
        st, html = http_get(url)
    except FetchError as e:
        entry["reason"] = f"channel_page_{e}"
        return entry
    entry["tried"].append("videos")
    meta, videos = parse_channel_page(html)
    if not meta.get("channelId") or not videos:
        # 영상이 하나도 없거나 채널 페이지 판독 실패
        if meta.get("channelId"):
            entry["channelId"] = meta["channelId"]
            entry["channelTitle"] = meta.get("title")
            entry["handle"] = meta.get("handle")
            entry["reason"] = "no_videos_on_channel"
        else:
            entry["reason"] = "channel_page_parse_failed"
        entry["status"] = "no_candidate"
        return entry
    entry["channelId"] = meta["channelId"]
    entry["channelTitle"] = meta.get("title")
    entry["handle"] = meta.get("handle")
    time.sleep(sleep_s)
    cache.setdefault("channelByKey", {})[key] = meta["channelId"]
    # 후보 풀 = /videos + (필요 시) 채널 내 검색
    pool = list(videos)
    best, best_kind = pick_best(name, pool)
    team_like = looks_like_team(name, meta.get("title"), meta.get("handle"),
                                 meta.get("description"), meta.get("keywords"))
    shared_ids = shared_channel_ids(cache)
    shared = meta["channelId"] in shared_ids

    def acceptable(c):
        if c is None:
            return False
        if title_has_team(name, c["title"]):
            return True
        return team_like and not shared

    need_search = (best is None) or (RANK.get(best_kind, 9) > 1)
    if best is not None and not acceptable(best):
        need_search = True
    queries = ([] if team_like and not shared else [name]) + SEARCH_ROUNDS
    for q in queries:
        if not need_search:
            break
        try:
            st2, html2 = http_get(channel_search_url(meta["channelId"], q))
        except FetchError:
            entry["tried"].append(f"search:{q}:fail")
            time.sleep(sleep_s)
            continue
        entry["tried"].append(f"search:{q}")
        sv = parse_search_page(html2, meta["channelId"])
        pool.extend(sv)
        best, best_kind = pick_best(name, pool)
        if best is not None and RANK.get(best_kind, 9) <= 1 and acceptable(best):
            break
        time.sleep(sleep_s)
    # 검토용 상위 후보 메타(캐시에 남겨 나중에 감사 가능)
    scored = []
    seen = set()
    for c in pool:
        if c["videoId"] in seen:
            continue
        s = score_candidate(name, c)
        if s is None:
            continue
        seen.add(c["videoId"])
        scored.append((s, c))
    scored.sort(key=lambda x: x[0])
    entry["candidates"] = [
        {"videoId": c["videoId"], "title": c["title"], "kind": classify(c["title"]),
         "duration": c.get("duration"), "views": c.get("views"), "source": c.get("source")}
        for _, c in scored[:5]
    ]
    eligible = [(s, c) for s, c in scored if acceptable(c)]
    if best is None or not eligible:
        entry["reason"] = "team_video_not_found_on_channel" if scored else "no_song_candidate"
        entry["status"] = "no_candidate"
        return entry
    # oEmbed 검증: 최종 후보부터 순서대로 시도, 실패 시 다음 후보로
    for s, c in eligible[:5]:
        vid = c["videoId"]
        ost, o = oembed(vid)
        time.sleep(sleep_s)
        if ost != 200 or not isinstance(o, dict) or "title" not in o:
            entry["tried"].append(f"oembed_fail:{vid}:{ost}")
            continue
        otitle = o.get("title") or ""
        oauthor = o.get("author_name") or ""
        aurl = o.get("author_url") or ""
        tmatch = title_equal(otitle, c["title"])
        cmatch = oembed_channel_match(o, meta["channelId"], meta.get("handle"))
        if not tmatch:
            entry["tried"].append(f"title_mismatch:{vid}")
            continue
        if not cmatch:
            entry["tried"].append(f"channel_mismatch:{vid}:{aurl}")
            continue
        kind = classify(c["title"])
        rec = {
            "teamKey": key,
            "name": name,
            "videoId": vid,
            "url": "https://www.youtube.com/watch?v=" + vid,
            "embedUrl": "https://www.youtube.com/embed/" + vid,
            "title": otitle,
            "author": oauthor,
            "verified": True,
            "verifiedAt": now_iso(),
            "videoKind": kind,
            "authorUrl": aurl,
            "channelId": meta["channelId"],
            "oembedHttp": ost,
            "titleMatch": True,
            "channelMatch": True,
            "titleHasTeamName": title_has_team(name, otitle),
            "officialChannelSource": "profile.links.youtube",
            "evidence": None,
        }
        entry["record"] = rec
        entry["status"] = "ok"
        entry["reason"] = None
        return entry
    entry["reason"] = "oembed_or_match_failed"
    entry["status"] = "no_candidate"
    return entry


# --------------------------------------------------------------------------- merge
def merge(cache: dict, dry: bool = False):
    doc = json.loads(VIDEOS.read_text(encoding="utf-8"))
    existing = doc.get("teams") or []
    have = {v["teamKey"] for v in existing}
    targets, skipped = load_targets()
    by_key = cache.get("byKey") or {}
    added = []
    for t in targets:
        e = by_key.get(t["teamKey"])
        if not e or e.get("status") != "ok" or not e.get("record"):
            continue
        rec = e["record"]
        if rec["teamKey"] in have:
            continue
        have.add(rec["teamKey"])
        added.append(rec)
    if not dry:
        new_teams = existing + added
        doc["teams"] = new_teams
        doc["count"] = len(new_teams)
        doc["generatedAt"] = now_iso()
        VIDEOS.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return existing, added, skipped, targets, by_key


def summarize(cache: dict):
    targets, skipped = load_targets()
    by_key = cache.get("byKey") or {}
    from collections import Counter
    status = Counter()
    reasons = Counter()
    for t in targets:
        e = by_key.get(t["teamKey"])
        if not e:
            status["pending"] += 1
            continue
        status[e.get("status")] += 1
        if e.get("status") != "ok":
            r = (e.get("reason") or "unknown")
            r = re.sub(r"http \d+", "http_xxx", r)
            reasons[r] += 1
    return {"targets": len(targets), "skipped_not_in_idol_teams": len(skipped),
            "status": dict(status), "reasons": dict(reasons.most_common())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default="/tmp/oshiste_team_videos_cache.json")
    ap.add_argument("--limit", type=int, default=0, help="이번 실행에서 처리할 최대 팀 수")
    ap.add_argument("--time-budget", type=float, default=240.0, help="이번 실행 시간 예산(초)")
    ap.add_argument("--sleep", type=float, default=0.35, help="YouTube 요청 사이 딜레이(초)")
    ap.add_argument("--merge", action="store_true", help="캐시 결과를 data/team_videos.json 에 병합")
    ap.add_argument("--dry-merge", action="store_true")
    ap.add_argument("--retry-errors", action="store_true", help="error 상태 팀도 재시도")
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--only", default="", help="쉼표로 구분한 teamKey 만 처리")
    args = ap.parse_args()

    cpath = Path(args.cache)
    if cpath.exists():
        cache = json.loads(cpath.read_text(encoding="utf-8"))
    else:
        cache = {"version": 1, "updatedAt": None, "byKey": {}}
    by_key = cache.setdefault("byKey", {})

    if args.merge or args.dry_merge:
        existing, added, skipped, targets, by_key = merge(cache, dry=args.dry_merge)
        print(json.dumps({"existing": len(existing), "added": len(added),
                          "total": len(existing) + len(added),
                          "added_sample": [a["name"] for a in added[:10]]}, ensure_ascii=False))
        print(json.dumps(summarize(cache), ensure_ascii=False))
        return

    if args.summary:
        print(json.dumps(summarize(cache), ensure_ascii=False))
        return

    targets, skipped = load_targets()
    if args.only:
        only = {x.strip() for x in args.only.split(",") if x.strip()}
        targets = [t for t in targets if t["teamKey"] in only]
    done = 0
    started = time.time()
    for t in targets:
        if args.limit and done >= args.limit:
            break
        if time.time() - started > args.time_budget:
            break
        prev = by_key.get(t["teamKey"])
        if prev and prev.get("status") in ("ok", "no_candidate", "no_videos_on_channel", "channel_page_parse_failed"):
            continue
        if prev and prev.get("status") == "error" and not args.retry_errors:
            continue
        entry = process_team(t, cache, sleep_s=args.sleep)
        by_key[t["teamKey"]] = entry
        cache["updatedAt"] = now_iso()
        cpath.parent.mkdir(parents=True, exist_ok=True)
        cpath.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        done += 1
        r = entry.get("record")
        print(f"[{done}] {t['name']} -> {entry['status']} {entry.get('reason') or ''} "
              f"{(r or {}).get('videoKind','')} {(r or {}).get('title','')[:60]}", flush=True)
        time.sleep(args.sleep)
    print("processed", done, json.dumps(summarize(cache), ensure_ascii=False))


if __name__ == "__main__":
    main()
