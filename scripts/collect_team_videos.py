#!/usr/bin/env python3
"""오시스테 `data/team_videos.json` 대표곡 MV 수집기 (재실행 가능·증분).

매 실행 두 가지를 한다.
1) 신규(미수집) 팀: `data/idol_team_profiles.json` 중 `links.youtube`(공식 채널)가 있는데
   아직 `data/team_videos.json`에 없는 팀을 대상으로, 그 공식 채널의 영상 탭을 읽어
   대표곡 영상 후보를 고르고 YouTube oEmbed(HTTP 200)로 title/author 를 검증한 뒤
   캐시에 쌓는다.
2) 기존 팀 재확인(`--refresh N`): `data/team_videos_state.json` 의 checkedAt 이 오래된 순으로
   N팀만 다시 훑어, 신작 MV(같은 종류·더 새 게시)나 더 나은 종류의 영상(승격)이 oEmbed 검증을
   통과하면 그 팀 레코드만 교체한다. 없으면 그대로 보존한다.
`--merge` 로 캐시 결과를 `data/team_videos.json` 에 병합한다(추가·갱신이 있을 때만 기록).

원칙
- 기존 `team_videos.json` 항목은 절대 덮어쓰지 않는다(신규는 추가만; 기존 팀은 --refresh 검증된
  업그레이드만 같은 teamKey 로 교체하고, 다운그레이드·삭제는 하지 않는다).
- teamKey = sync_idol_stay.py 의 `_norm_name`, name = idol_teams.json 의 name.
- 후보는 프로필 links.youtube 의 공식 채널(채널ID·핸들 일치)에서만.
- MV > LIVE > Lyric > Image Movie > 공식 곡 영상 순, Shorts·토크·티저·예고 제외.
- oEmbed 200 + 채널 일치 + 제목 일치만 채택.
- YouTube 요청은 순차 + 짧은 딜레이, 429/5xx 는 백오프 후 재시도.
- 신작 판정: 후보가 채널 RSS(최신 15개, 정확한 게시 시각)에 있고 현재 영상보다 늦게 게시됐을 때만.
  현재 영상이 RSS 에 없으면(최근 15개보다 오래됨) RSS 에 있는 후보는 모두 더 새 영상이다.
  더 나은 종류의 후보(승격)도 신작 확인을 통과해야 한다.

사용
  python3 scripts/collect_team_videos.py --cache /path/cache.json --time-budget 240
  python3 scripts/collect_team_videos.py --cache /path/cache.json --limit 40 --refresh 40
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
STATE = DATA / "team_videos_state.json"
RSS_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={}"
REFRESHABLE_KINDS = {"official_mv", "official_live_mv"}  # 신작 MV 로 갱신을 허용하는 종류(같은 종류일 때)
STATE_NOTE = ("오시스테 대표곡 MV(data/team_videos.json) 기존 팀 재확인 시각. "
              "sync-team-videos.yml 이 checkedAt 이 오래된 순으로 하루 소량만 다시 확인해 신작 MV 가 나오면 갱신한다. "
              "checkedAt 이 없는 팀은 레코드의 verifiedAt 으로 정렬한다.")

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


def parse_rss_feed(xml_text: str) -> dict:
    """YouTube 채널 RSS(최신 15개) → {videoId: published ISO}."""
    out = {}
    for m in re.finditer(r"<entry\b[^>]*>(.*?)</entry>", xml_text or "", re.S):
        body = m.group(1)
        vid = re.search(r"<yt:videoId>\s*([^<\s]+)\s*</yt:videoId>", body)
        pub = re.search(r"<published>\s*([^<\s]+)\s*</published>", body)
        if vid and pub:
            out[vid.group(1)] = pub.group(1)
    return out


def _iso_ts(value) -> float:
    """ISO 시각 문자열 → epoch 초. 해석 불가면 0."""
    try:
        return dt.datetime.fromisoformat(str(value)).timestamp()
    except Exception:  # noqa: BLE001
        return 0.0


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
    r"(?<![a-z])asmr(?![a-z])",  # ASMR·수면용 영상 (곡 영상 아님)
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


def name_variants(name: str, aliases=None) -> list:
    """팀 이름 + 프로필 aliases(사람이 확인한 다른 표기, 예: 'Stray Kids'). 빈 값·중복 제거."""
    out = []
    for raw in [name] + list(aliases or []):
        s = nfkc(str(raw or "")).strip()
        if s and s not in out:
            out.append(s)
    return out


def _title_has_name(name: str, title: str) -> bool:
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


def title_has_team(name: str, title: str, aliases=None) -> bool:
    return any(_title_has_name(v, title) for v in name_variants(name, aliases))


def score_candidate(name: str, c: dict, aliases=None):
    """(rank, title_has_team, views) 낮을수록 좋음. 자격 없으면 None."""
    kind = classify(c["title"])
    if not kind:
        return None
    dur = c.get("duration")
    if dur is not None and (dur < MIN_DURATION_SEC or dur > MAX_DURATION_SEC):
        return None
    tht = title_has_team(name, c["title"], aliases)
    # 분류 키워드 없는 일반 영상(official_song_video)은 팀 이름이 제목에 있어야만 채택
    if kind == "official_song_video" and not tht:
        return None
    return (RANK[kind], 0 if tht else 1, -c.get("views", 0))


def pick_best(name: str, videos: list, aliases=None):
    scored = []
    for c in videos:
        s = score_candidate(name, c, aliases)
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
        aliases = [str(a).strip() for a in (p.get("aliases") or []) if str(a).strip()]
        targets.append({"name": official_name, "teamKey": key, "youtube": yt, "aliases": aliases})
    return targets, skipped


def alias_map_by_key() -> dict:
    """프로필 teams[].aliases → {teamKey: [aliases]} (기존 레코드 재확인에서도 별칭 매칭에 쓴다)."""
    out = {}
    try:
        for p in (json.loads(PROFILES.read_text(encoding="utf-8")).get("teams") or []):
            aliases = [str(a).strip() for a in (p.get("aliases") or []) if str(a).strip()]
            if aliases and p.get("name"):
                out[_norm_name(p["name"])] = aliases
    except Exception:  # noqa: BLE001 - 별칭은 선택 정보
        pass
    return out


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


def _looks_like_team_name(name: str, channel_title: str | None, handle: str | None,
                          description: str | None = None, keywords: str | None = None) -> bool:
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


def looks_like_team(name: str, channel_title: str | None, handle: str | None,
                    description: str | None = None, keywords: str | None = None,
                    aliases=None) -> bool:
    """채널 이름·핸들·소개·키워드에 팀 이름(또는 프로필 aliases)이 있으면 이 팀의 공식 채널로 본다."""
    return any(_looks_like_team_name(v, channel_title, handle, description, keywords)
               for v in name_variants(name, aliases))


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
    aliases = t.get("aliases") or []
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
    best, best_kind = pick_best(name, pool, aliases)
    team_like = looks_like_team(name, meta.get("title"), meta.get("handle"),
                                 meta.get("description"), meta.get("keywords"), aliases)
    shared_ids = shared_channel_ids(cache)
    shared = meta["channelId"] in shared_ids

    def acceptable(c):
        if c is None:
            return False
        if title_has_team(name, c["title"], aliases):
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
        best, best_kind = pick_best(name, pool, aliases)
        if best is not None and RANK.get(best_kind, 9) <= 1 and acceptable(best):
            break
        time.sleep(sleep_s)
    # 검토용 상위 후보 메타(캐시에 남겨 나중에 감사 가능)
    scored = []
    seen = set()
    for c in pool:
        if c["videoId"] in seen:
            continue
        s = score_candidate(name, c, aliases)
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
            "titleHasTeamName": title_has_team(name, otitle, aliases),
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


# --------------------------------------------------------------------------- refresh (기존 팀 신작 MV 재확인)
def rss_published_map(channel_id: str, cache: dict | None = None) -> dict:
    """채널 RSS 최신 15개 영상의 게시 시각(정확한 ISO). 실패 시 빈 dict."""
    if cache is not None:
        m = cache.setdefault("rssByChannel", {})
        if channel_id in m:
            return m[channel_id] or {}
    out = {}
    try:
        st, xml = http_get(RSS_URL.format(channel_id), timeout=25, retries=2)
        if st == 200:
            out = parse_rss_feed(xml)
    except FetchError:
        out = {}
    if cache is not None:
        cache.setdefault("rssByChannel", {})[channel_id] = out
    return out


def load_state(path) -> dict:
    p = Path(path)
    if p.exists():
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(doc, dict):
                doc.setdefault("checkedAt", {})
                return doc
        except Exception:  # noqa: BLE001
            pass
    return {"schema": 1, "note": STATE_NOTE, "updatedAt": None, "checkedAt": {}}


def save_state(path, state: dict):
    p = Path(path)
    state.setdefault("schema", 1)
    state.setdefault("note", STATE_NOTE)
    state["updatedAt"] = now_iso()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def order_existing_for_refresh(existing: list, state: dict, only=None) -> list:
    """기존 레코드를 checkedAt 오래된 순으로. checkedAt 이 없으면 verifiedAt 으로 정렬한다."""
    checked = (state or {}).get("checkedAt") or {}
    rows = []
    for rec in existing:
        key = rec.get("teamKey")
        if not key:
            continue
        if only and key not in only:
            continue
        ts = checked.get(key) or rec.get("verifiedAt") or ""
        rows.append((_iso_ts(ts), key, rec))
    rows.sort(key=lambda r: (r[0], r[1]))
    return [r[2] for r in rows]


def refresh_candidates(name: str, cur: dict, videos: list, rss: dict | None,
                       team_like: bool, shared: bool, aliases=None) -> list:
    """기존 레코드 cur 를 갱신할 후보(좋은 순). 보존 원칙을 지키는 후보만 돌려준다.

    - 후보는 반드시 현재보다 새 게시임을 RSS 로 확인해야 한다(신작만):
      RSS 에 없거나, 현재 영상도 RSS 에 있고 후보가 그 이하 게시면 제외.
    - RANK 가 현재보다 좋으면 승격(better_kind), 같은 RANK 이면 official_mv 계열
      (REFRESHABLE_KINDS)만 newer_mv 로 허용.
    - RANK 가 더 나쁜 후보는 넣지 않는다(다운그레이드 금지).
    """
    cur_kind = cur.get("videoKind") or classify(cur.get("title") or "") or "official_mv"
    cur_rank = RANK.get(cur_kind, 9)
    cur_id = cur.get("videoId")
    rss = rss or {}
    cur_pub = rss.get(cur_id)

    def acceptable(c):
        if title_has_team(name, c["title"], aliases):
            return True
        return team_like and not shared

    out = []
    for c in videos:
        if c.get("videoId") == cur_id:
            continue
        kind = classify(c["title"])
        if not kind or score_candidate(name, c, aliases) is None:
            continue
        if not acceptable(c):
            continue
        rank = RANK[kind]
        if rank > cur_rank:
            continue  # 다운그레이드 금지
        if rank == cur_rank and kind not in REFRESHABLE_KINDS:
            continue  # 같은 종류는 official_mv 계열만 신작 갱신 대상
        pub = rss.get(c["videoId"])
        if not pub:
            continue  # 새 게시임을 확인 못 하면 보존
        if cur_pub and _iso_ts(pub) <= _iso_ts(cur_pub):
            continue  # 현재 영상보다 새것이 아님 → 보존
        out.append({"c": c, "kind": kind,
                    "upgradeReason": "newer_mv" if rank == cur_rank else "better_kind",
                    "published": pub})
    out.sort(key=lambda x: (RANK[x["kind"]], -_iso_ts(x["published"]), -x["c"].get("views", 0)))
    return out


def refresh_team(rec: dict, cache: dict, sleep_s: float = 0.35, aliases=None) -> dict:
    """기존 팀 1개의 공식 채널을 다시 훑는다. 갱신 후보가 없으면 action=keep(레코드 보존)."""
    key = rec["teamKey"]
    name = rec["name"]
    aliases = aliases or []
    cid = rec.get("channelId")
    entry = {
        "mode": "refresh", "name": name, "teamKey": key,
        "previousVideoId": rec.get("videoId"),
        "previousTitle": rec.get("title"), "previousKind": rec.get("videoKind"),
        "status": "error", "action": "keep", "reason": None, "tried": [],
        "channelId": cid, "record": None, "upgradeReason": None, "published": None,
        "candidates": [], "at": now_iso(), "checkedAt": None,
    }
    if not cid:
        entry["status"] = "no_candidate"
        entry["reason"] = "no_channel_id"
        entry["checkedAt"] = now_iso()
        return entry
    url = f"https://www.youtube.com/channel/{cid}/videos"
    try:
        st, html = http_get(url)
    except FetchError as e:
        entry["reason"] = f"channel_page_{e}"
        return entry
    entry["tried"].append("videos")
    meta, videos = parse_channel_page(html)
    if not meta.get("channelId") or not videos:
        entry["status"] = "no_candidate"
        entry["reason"] = "no_videos_on_channel" if meta.get("channelId") else "channel_page_parse_failed"
        if meta.get("channelId"):
            entry["checkedAt"] = now_iso()
        return entry
    if meta["channelId"] != cid:
        # 다른 채널 페이지가 왔다(리다이렉트·채널 변경 등) — 남의 영상으로 덮어쓰지 않는다.
        entry["status"] = "no_candidate"
        entry["reason"] = "channel_id_mismatch"
        return entry
    time.sleep(sleep_s)
    team_like = looks_like_team(name, meta.get("title"), meta.get("handle"),
                                 meta.get("description"), meta.get("keywords"), aliases)
    shared = meta["channelId"] in shared_channel_ids(cache)
    rss = rss_published_map(cid, cache)
    time.sleep(sleep_s)
    cands = refresh_candidates(name, rec, videos, rss, team_like, shared, aliases)
    entry["candidates"] = [
        {"videoId": x["c"]["videoId"], "title": x["c"]["title"], "kind": x["kind"],
         "upgradeReason": x["upgradeReason"], "published": x.get("published"),
         "duration": x["c"].get("duration"), "views": x["c"].get("views")}
        for x in cands[:5]
    ]
    entry["checkedAt"] = now_iso()
    entry["status"] = "no_candidate"
    if not cands:
        entry["reason"] = "no_newer_or_better_candidate"
        return entry
    for x in cands[:5]:
        c = x["c"]
        vid = c["videoId"]
        ost, o = oembed(vid)
        time.sleep(sleep_s)
        if ost != 200 or not isinstance(o, dict) or "title" not in o:
            entry["tried"].append(f"oembed_fail:{vid}:{ost}")
            continue
        otitle = o.get("title") or ""
        oauthor = o.get("author_name") or ""
        aurl = o.get("author_url") or ""
        if not title_equal(otitle, c["title"]):
            entry["tried"].append(f"title_mismatch:{vid}")
            continue
        if not oembed_channel_match(o, meta["channelId"], meta.get("handle")):
            entry["tried"].append(f"channel_mismatch:{vid}:{aurl}")
            continue
        kind = x["kind"]
        new_rec = {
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
            "titleHasTeamName": title_has_team(name, otitle, aliases),
            "officialChannelSource": rec.get("officialChannelSource") or "profile.links.youtube",
            "evidence": None,
        }
        entry["record"] = new_rec
        entry["status"] = "ok"
        entry["action"] = "upgrade"
        entry["reason"] = None
        entry["upgradeReason"] = x["upgradeReason"]
        entry["published"] = x.get("published")
        return entry
    entry["reason"] = "oembed_or_match_failed"
    return entry


# --------------------------------------------------------------------------- merge
def _valid_record(rec) -> bool:
    """team_videos.json 레코드로 저장해도 되는 최소 조건(oEmbed 200 검증 완료)."""
    return (isinstance(rec, dict) and rec.get("verified") is True and rec.get("oembedHttp") == 200
            and rec.get("videoKind") in RANK and bool(rec.get("teamKey")) and bool(rec.get("name"))
            and re.fullmatch(r"[A-Za-z0-9_-]{6,20}", str(rec.get("videoId") or "")) is not None)


def merge(cache: dict, dry: bool = False):
    """캐시 결과를 data/team_videos.json 에 병합.

    - 신규 팀: 아직 없는 teamKey 만 추가한다(기존 항목은 건드리지 않는다).
    - 기존 팀 갱신: mode=refresh·action=upgrade 항목만 교체한다. 같은 종류는 newer_mv 확인분만,
      RANK 가 나빠지는 교체는 하지 않는다(다운그레이드 금지).
    - 추가·갱신이 있을 때만 파일을 다시 쓴다(변경 없으면 generatedAt 도 그대로).
    """
    doc = json.loads(VIDEOS.read_text(encoding="utf-8"))
    existing = list(doc.get("teams") or [])
    new_teams = list(existing)
    index = {v["teamKey"]: i for i, v in enumerate(new_teams)}
    targets, skipped = load_targets()
    by_key = cache.get("byKey") or {}
    added = []
    for t in targets:
        e = by_key.get(t["teamKey"])
        if not e or e.get("status") != "ok" or not e.get("record"):
            continue
        rec = e["record"]
        if rec.get("teamKey") in index or rec.get("teamKey") != t["teamKey"]:
            continue
        if not _valid_record(rec):
            continue
        index[rec["teamKey"]] = len(new_teams)
        new_teams.append(rec)
        added.append(rec)
    updated = []
    for key, e in by_key.items():
        if not isinstance(e, dict) or e.get("mode") != "refresh" or e.get("action") != "upgrade":
            continue
        rec = e.get("record")
        i = index.get(key)
        if i is None or not _valid_record(rec) or rec.get("teamKey") != key:
            continue
        cur = new_teams[i]
        if rec["videoId"] == cur.get("videoId"):
            continue
        if RANK.get(rec["videoKind"], 9) > RANK.get(cur.get("videoKind"), 9):
            continue  # 다운그레이드 금지
        if rec["videoKind"] == cur.get("videoKind") and e.get("upgradeReason") != "newer_mv":
            continue  # 같은 종류는 신작(newer_mv) 확인분만 교체
        updated.append({"teamKey": key, "name": rec.get("name"), "videoId": rec["videoId"],
                        "videoKind": rec["videoKind"], "upgradeReason": e.get("upgradeReason"),
                        "previousVideoId": cur.get("videoId"), "previousKind": cur.get("videoKind")})
        new_teams[i] = rec
    if not dry and (added or updated):
        doc["teams"] = new_teams
        doc["count"] = len(new_teams)
        doc["generatedAt"] = now_iso()
        # 🆔 teamId 복사(가산 필드 · 2027-01-02 Phase 1) — team_videos.teams[].teamId. 레지스트리에 없는 키는 그대로 둔다.
        try:
            import team_ids as _team_ids
            _team_ids.stamp_team_videos_doc(doc, _team_ids.load(str(ROOT)))
        except Exception as exc:  # noqa: BLE001 — teamId 없이도 MV 목록은 쓴다
            print("TEAM_VIDEOS team_ids skipped %s" % type(exc).__name__)
        VIDEOS.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return existing, added, updated, skipped, targets, by_key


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
    ap.add_argument("--refresh", type=int, default=0,
                    help="기존 팀 레코드를 다시 확인할 최대 팀 수(checkedAt 오래된 순, 신작 MV·승격만 갱신)")
    ap.add_argument("--state", default=str(STATE), help="기존 팀 재확인 시각 상태 파일")
    args = ap.parse_args()

    cpath = Path(args.cache)
    if cpath.exists():
        cache = json.loads(cpath.read_text(encoding="utf-8"))
    else:
        cache = {"version": 1, "updatedAt": None, "byKey": {}}
    by_key = cache.setdefault("byKey", {})

    if args.merge or args.dry_merge:
        existing, added, updated, skipped, targets, by_key = merge(cache, dry=args.dry_merge)
        print(json.dumps({"existing": len(existing), "added": len(added), "updated": len(updated),
                          "total": len(existing) + len(added),
                          "added_sample": [a["name"] for a in added[:10]],
                          "updated_sample": [f"{u['name']}: {u['previousVideoId']} -> {u['videoId']} "
                                             f"({u['upgradeReason']})" for u in updated[:10]]},
                         ensure_ascii=False))
        print(json.dumps(summarize(cache), ensure_ascii=False))
        return

    if args.summary:
        print(json.dumps(summarize(cache), ensure_ascii=False))
        return

    targets, skipped = load_targets()
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    if only:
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
    print("processed", done, json.dumps(summarize(cache), ensure_ascii=False), flush=True)

    # 기존 팀 신작 MV 재확인: checkedAt 이 오래된 순으로 --refresh 팀만
    rdone = 0
    if args.refresh and args.refresh > 0:
        state = load_state(args.state)
        existing = json.loads(VIDEOS.read_text(encoding="utf-8")).get("teams") or []
        queue = order_existing_for_refresh(existing, state, only=only or None)
        aliases_by_key = alias_map_by_key()
        for rec in queue:
            if rdone >= args.refresh:
                break
            if time.time() - started > args.time_budget:
                break
            entry = refresh_team(rec, cache, sleep_s=args.sleep, aliases=aliases_by_key.get(rec["teamKey"]))
            by_key[rec["teamKey"]] = entry
            cache["updatedAt"] = now_iso()
            cpath.parent.mkdir(parents=True, exist_ok=True)
            cpath.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            if entry.get("checkedAt") and entry.get("status") in ("ok", "no_candidate"):
                state.setdefault("checkedAt", {})[rec["teamKey"]] = entry["checkedAt"]
                save_state(args.state, state)
            rdone += 1
            r = entry.get("record")
            if r:
                detail = (f"{entry.get('upgradeReason')} {r.get('videoKind')} {r.get('videoId')} "
                          f"{(r.get('title') or '')[:50]}")
            else:
                detail = entry.get("reason") or ""
            print(f"[refresh {rdone}] {rec['name']} -> {entry['status']} {entry['action']} {detail} "
                  f"(was {rec.get('videoKind','')} {rec.get('videoId','')})", flush=True)
            time.sleep(args.sleep)
        print("refreshed", rdone, json.dumps({"checkedAt_total": len(state.get("checkedAt") or {})},
                                               ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
