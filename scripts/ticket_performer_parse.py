#!/usr/bin/env python3
"""오시스테 티켓 3사(TIGET·LivePocket·TicketDive) 출연진 파서 (토큰 0·표준 라이브러리).

T-399 실측에서 확인된 공개 페이지 구조만 파싱한다:

- LivePocket `https://livepocket.jp/e/{id}` (SSR HTML)
  · JSON-LD `Event` — name / startDate / location.name(회장) / description(都道府県 포함) /
    performer(이름, ` / ` 로 이어 붙은 문자열 가능) / organizer.
  · `オフィシャルリンク` 블록 — 이벤트 공식 링크(X·Instagram·TikTok·사이트).
    ⚠️ 이 링크는 **이벤트(주최) 기준**이라 출연 팀의 공식 링크가 아닐 수 있다
    (예: portalgraph·aoni_official·date_joqr 같은 플랫폼·소속사·방송국 계정).
    그래서 팀 귀속은 `attribute_official_links` 의 강한 이름 일치일 때만 한다.
- TicketDive `https://ticketdive.com/event/{key}` (`__NEXT_DATA__` SSR JSON)
  · eventDetail.stages[] — venue.name(회장) / openVenue(날짜) / artists[](id·이름).
  · 공식 SNS 링크 필드는 없다(2026-12-28 실측).
- TicketDive `https://ticketdive.com/artist/{id}` — artist{id,name,createdAt} +
  artistRelatedEntryNow[](title·date·venueName).
- TIGET `https://tiget.net/api/v1/performers/{id}` (JSON, 세션 쿠키 필요)
  · performer.twitter_accounts(공식 X — 표본 116명 전원 빈 배열), description, members.
  · TIGET 은 AWS WAF 가 있어 과다 요청 시 405 Human Verification 이 뜬다 → 파이프라인은
    이 API 를 기본 경로로 쓰지 않는다(선택 기능).

값이 없으면 지어내지 않는다. 회장 이름 → 도도부현 추정은 `venue_base` 의 공개 상호 목록만 쓴다.
"""
from __future__ import annotations

import html as _html
import json
import re
import unicodedata
from urllib.parse import urlparse

# --------------------------------------------------------------------------- 공통 문자열
_TAGS = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_NORM_STRIP = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")


def nfkc(s) -> str:
    return unicodedata.normalize("NFKC", str(s or ""))


def norm_name(s) -> str:
    """sync_idol_stay._norm_name 과 같은 규칙 — NFKC 소문자, 문자·숫자만."""
    return _NORM_STRIP.sub("", nfkc(s).lower())


def _clean(s) -> str:
    return _WS.sub(" ", _html.unescape(_TAGS.sub(" ", str(s or "")))).strip()


# --------------------------------------------------------------------------- 거점(도쿄·오사카·나고야·후쿠오카)
TARGET_BASES = ("東京", "大阪", "愛知", "福岡")
BASE_KO = {"東京": "도쿄", "大阪": "오사카", "愛知": "아이치", "福岡": "후쿠오카"}

_PREF_TO_BASE = {
    "東京都": "東京", "大阪府": "大阪", "愛知県": "愛知", "福岡県": "福岡",
}
_OTHER_PREF_RE = re.compile(
    r"(北海道|青森県|岩手県|宮城県|秋田県|山形県|福島県|茨城県|栃木県|群馬県|埼玉県|千葉県|"
    r"神奈川県|新潟県|富山県|石川県|福井県|山梨県|長野県|岐阜県|静岡県|三重県|滋賀県|京都府|"
    r"兵庫県|奈良県|和歌山県|鳥取県|島根県|岡山県|広島県|山口県|徳島県|香川県|愛媛県|高知県|"
    r"佐賀県|長崎県|熊本県|大分県|宮崎県|鹿児島県|沖縄県)"
)
_PREF_ANY_RE = re.compile(
    r"(東京都|大阪府|愛知県|福岡県|北海道|青森県|岩手県|宮城県|秋田県|山形県|福島県|茨城県|"
    r"栃木県|群馬県|埼玉県|千葉県|神奈川県|新潟県|富山県|石川県|福井県|山梨県|長野県|岐阜県|"
    r"静岡県|三重県|滋賀県|京都府|兵庫県|奈良県|和歌山県|鳥取県|島根県|岡山県|広島県|山口県|"
    r"徳島県|香川県|愛媛県|高知県|佐賀県|長崎県|熊本県|大分県|宮崎県|鹿児島県|沖縄県)"
)

# 회장 상호 → 도시(도도부현). 공개 상호에 들어간 지명만 본다(추측 금지).
_NAGOYA_RE = re.compile(
    r"名古屋|栄(?:駅|RAD|\b)|伏見|金山|今池|大須|新栄|千種|愛知|一宮|豊田|岡崎|刈谷|春日井|小牧|半田|"
    r"東海市|豊橋|豊川|蒲郡|安城|西尾|碧南|高浜|知立|瀬戸|尾張|犬山|江南|岩倉|可児|美濃|岐阜|"
    r"HeartLand|heartland|HOLIDAY NEXT|Holiday Next|3STAR|ボトムライン|Bottom Line|Bay5|"
    r"club LOVE|ZION|WAZZ|vijon|Vijon|Space Zero|スペースゼロ|ディスカバリー|MAGNET|Magnet|"
    r"Lucky Hall|ラッキーホール|BFM|ell\.?FITS|CAMELLIA|KNOTT|音市場|OYS|名駅|久屋|矢場町|上前津|"
    r"東別院|鶴舞|御器所|新瑞橋|八事|本山|東山公園|星ヶ丘|藤が丘|長久手|岩塚|中村公園|中村日赤|"
    r"本陣|亀島|太閤通|米野|黄金|烏森|津島|稲沢|国府宮|清洲|枇杷島|甚目寺"
)
_FUKUOKA_RE = re.compile(
    r"福岡|博多|天神|北九州|小倉|久留米|大牟田|筑後|中洲|宗像|飯塚|直方|太宰府|大野城|那珂川|糸島|"
    r"古賀|福津|糟屋|志免|須恵|宇美|篠栗|朝倉|筑紫野|基山|鳥栖|"
    r"BEAT STATION|DRUM Be|DRUM SON|DRUM LOGOS|GRAF|Queblick|the voodoo lounge|Kieth Flack|"
    r"Public Space|スパイラル|Spiral|Buddy Buddy|A\.LIVE|masurao|INSA"
)
_OSAKA_RE = re.compile(
    r"大阪|梅田|心斎橋|難波|なんば|アメ村|アメリカ村|堺|天王寺|本町|中崎|江坂|北堀江|枚方|東大阪|"
    r"阿倍野|西九条|弁天町|福島|十三|淡路|大正|南堀江|恵美須|動物園前|天下茶屋|吹田|豊中|谷町|"
    r"長堀|四ツ橋|淀屋橋|天満|扇町|ドーム前|守口|門真|八尾|高槻|茨木|寝屋川|交野|堺筋|"
    r"OSAKA|Osaka|Namba|SUNHALL|amHALL|アムホール|Panhead|CLAPPER|SHOVEL|VARON|Zeela|BANGBOO|"
    r"SOMALI|CONPASS|ODYSSEY|Banana ?Hall|バナナホール|RUIDO|ROCKTOWN|DROP|Pangea|AtlantiS|"
    r"世界館|ナンバーゲート|GOITH|Goith|京橋|天満橋|森ノ宮|上本町|鶴橋|桃谷|寺田町|西田辺|長居|"
    r"我孫子|北花田|新金岡|なかもず|中百舌鳥|三国ヶ丘|堺東|岸和田|貝塚|泉佐野|りんくう|泉大津|"
    r"富田林|河内長野|松原|羽曳野|藤井寺|柏原|久宝寺|平野|喜連瓜破|出戸|長原|摂津|JANUS|"
    r"サンケイホール|MUSE|Zepp|ZEPP|なんばHatch|難波Hatch|オリックス劇場|メルパルク"
)
_TOKYO_RE = re.compile(
    r"東京|渋谷|Shibuya|SHIBUYA|新宿|Shinjuku|SHINJUKU|池袋|Ikebukuro|IKEBUKURO|下北沢|"
    r"Shimokitazawa|SHIMOKITAZAWA|秋葉原|Akihabara|AKIHABARA|AKIBA|Akiba|上野|品川|代官山|中野|"
    r"高円寺|吉祥寺|横浜|川崎|恵比寿|EBISU|Ebisu|五反田|GOTANDA|Gotanda|六本木|ROPPONGI|目黒|"
    r"赤坂|神田|水道橋|後楽園|高田馬場|新大久保|代々木|原宿|表参道|青山|麻布|広尾|大崎|田町|"
    r"浜松町|新橋|有楽町|銀座|御徒町|鶯谷|日暮里|田端|駒込|巣鴨|大塚|北千住|赤羽|王子|板橋|"
    r"練馬|阿佐ヶ谷|荻窪|三軒茶屋|初台|幡ヶ谷|笹塚|経堂|豪徳寺|自由が丘|田園調布|大井町|大森|"
    r"蒲田|平和島|白金高輪|高輪|市ヶ谷|飯田橋|九段下|神保町|御茶ノ水|四ツ谷|四谷|目白|要町|"
    r"千川|両国|錦糸町|浅草|押上|蔵前|有明|豊洲|お台場|新横浜|桜木町|関内|武蔵小杉|溝の口|"
    r"二子玉川|大宮|浦和|さいたま|船橋|千葉|所沢|町田|八王子|立川|調布|府中|国分寺|三鷹|武蔵野|"
    r"TOKYO|Tokyo|Zirco|ZIRCO|duo MUSIC|O-EAST|O-WEST|O-CREST|O-nest|O-NEST|WOMB|club asia|"
    r"clubasia|LOFT ?9|LOFT X|Veats|WWW|VIDENT|Viblue|ROKA|aube|Atelier|DHNoA|BSホール|"
    r"エコロ|区民ホール|文具共和会館|バッシュ|ネコシアター|ステラボール|1000CLUB|Milkyway|Malcolm|"
    r"THE GAME|SHIDAX|harevutai|TwinBox|Twinbox|Twin Box|Kanadevia|ラクーア|SPACE ODD|CLUB251|"
    r"clubSCIENCE|SCIENCE|チェルシー|CHERUSI|チェルシーホテル|科学技術館|星稜|プリンス|"
    r"下北|早稲田|信濃町|千駄ヶ谷|東北沢|世田谷|駒沢|成城|明大前|永福町|浜田山|高井戸|西荻窪|"
    r"東中野|野方|鷺ノ宮|井荻|上井草|西武新宿|小竹向原|江古田|新桜台|桜台|中村橋|富士見台|"
    r"練馬高野台|石神井公園|大泉学園|新秋津|西所沢|小手指|武蔵藤沢|仏子|元加治|東飯能|"
    r"西日暮里|三河島|南千住|綾瀬|亀有|金町|亀戸|平井|新小岩|小岩|市川|本八幡|西船橋|"
    r"津田沼|稲毛|幕張|海浜幕張|浦安|新浦安|舞浜|葛西|瑞江|篠崎|北習志野|習志野|八千代|"
    r"勝田台|佐倉|成田|松戸|北松戸|馬橋|新松戸|北小金|南流山|三郷|八潮|草加|越谷|北浦和|"
    r"南浦和|蕨|西川口|川口|赤羽|十条|東十条|上中里|尾久|水天宮前|人形町|馬喰町|東日本橋|"
    r"浅草橋|本所吾妻橋|門前仲町|木場|東陽町|南砂町|西葛西|葛西臨海公園|一之江|潮見|新木場|"
    r"東雲|辰巳|豊洲|勝どき|月島|築地|東銀座|新富町|八丁堀|茅場町|日本橋|三越前|新日本橋|"
    r"小伝馬町|岩本町|末広町|仲御徒町|上野広小路|湯島|本郷|東大前|根津|千駄木|西日暮里|"
    r"町屋|北千住|小菅|堀切|牛田|鐘ヶ淵|東向島|曳舟|八広|四ツ木|京成立石|青砥|高砂|柴又|"
    r"金町|亀有|綾瀬|北綾瀬|六町|青井|西新井|梅島|五反野|足立|小台|熊野前|赤土小学校前|"
    r"江北|高野|扇大橋|足立小台|新田|赤羽|志茂|王子神谷|東十条|神谷町|六本木一丁目|"
    r"麻布十番|赤羽橋|芝公園|御成門|内幸町|虎ノ門|霞ケ関|国会議事堂前|溜池山王|永田町|"
    r"麹町|半蔵門|九段下|竹橋|大手町|二重橋前|日比谷|銀座一丁目|東銀座|築地市場|勝どき|"
    r"月島|銀座|新橋|汐留|大門|浜松町|田町|三田|泉岳寺|高輪ゲートウェイ|品川|北品川|"
    r"新馬場|青物横丁|鮫洲|立会川|大森海岸|平和島|大森町|梅屋敷|京急蒲田|雑色|六郷土手|"
    r"大鳥居|穴守稲荷|天空橋|羽田|羽田空港|天空橋|糀谷|大森|蒲田|矢口渡|武蔵新田|下丸子|"
    r"池上|蓮沼|沼部|多摩川|西馬込|馬込|中延|荏原町|旗の台|北千束|大岡山|緑が丘|自由が丘|"
    r"九品仏|尾山台|等々力|上野毛|二子玉川|二子新地|高津|溝の口|梶が谷|宮崎台|宮前平|"
    r"鷺沼|たまプラーザ|あざみ野|江田|市が尾|藤が丘|青葉台|田奈|長津田|つくし野|すずかけ台|"
    r"南町田|つきみ野|中央林間|相模大野|町田|成瀬|長津田|十日市場|中山|鴨居|小机|新横浜|"
    r"菊名|妙蓮寺|白楽|東白楽|反町|横浜|平沼橋|戸部|日ノ出町|桜木町|関内|石川町|山手|"
    r"根岸|磯子|新杉田|洋光台|港南台|本郷台|大船|北鎌倉|鎌倉|逗子|葉山|横須賀|衣笠|汐入|"
    r"横須賀中央|県立大学|堀ノ内|京急大津|馬堀海岸|浦賀|観音崎|三浦|三崎口|久里浜|"
    r"秋葉原|末広町|上野|浅草|本所吾妻橋|押上|錦糸町|両国|森下|清澄白河|門前仲町|"
    r"神楽坂|牛込神楽坂|飯田橋|九段下|市ヶ谷|四ツ谷|信濃町|千駄ケ谷|代々木|原宿|渋谷|"
    r"恵比寿|広尾|六本木|麻布十番|白金高輪|白金台|目黒|不動前|武蔵小山|西小山|洗足|"
    r"北千住|南千住|三ノ輪|入谷|上野|御徒町|秋葉原|神田|東京|有楽町|新橋|"
    r"浅草|本所吾妻橋|曳舟|東向島|鐘ヶ淵|堀切|牛田|北千住|綾瀬|亀有|金町|松戸|"
    r"バック|Bayside|ROPPONGI|EX THEATER|Zepp Diver|DiverCity|STELLAR|品川プリンス"
)


def pref_from_text(text) -> str:
    """문장 속 도도부현 표기(東京都·大阪府…)을 찾아 base(東京/大阪/愛知/福岡) 또는 'other'/'빈칸'."""
    t = nfkc(text)
    m = _PREF_ANY_RE.search(t)
    if not m:
        return ""
    return _PREF_TO_BASE.get(m.group(1), "other")


def venue_base(venue: str) -> str:
    """회장 이름 → base(東京/大阪/愛知/福岡) 또는 'other'(판별 불가 포함)."""
    v = nfkc(venue)
    if not v:
        return "other"
    p = pref_from_text(v)
    if p:
        return p
    if _NAGOYA_RE.search(v):
        return "愛知"
    if _FUKUOKA_RE.search(v):
        return "福岡"
    if _OSAKA_RE.search(v):
        return "大阪"
    if _TOKYO_RE.search(v):
        return "東京"
    return "other"


# --------------------------------------------------------------------------- X URL
_X_HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,30}$")
_X_HOSTS = {"x.com", "www.x.com", "twitter.com", "www.twitter.com", "mobile.twitter.com", "mobile.x.com"}
_X_RESERVED = frozenset((
    "i", "home", "search", "intent", "share", "hashtag", "settings", "messages", "explore",
    "login", "signup", "notifications", "account", "tos", "privacy", "download", "jobs",
))


def x_handle_from_url(url) -> str:
    """x.com / twitter.com URL → handle(대소문자 보존). 예약어·공유 링크는 빈칸."""
    try:
        u = urlparse(str(url or "").strip())
    except Exception:  # noqa: BLE001
        return ""
    host = (u.hostname or "").lower()
    if host not in _X_HOSTS:
        return ""
    path = (u.path or "").strip("/")
    if not path or "/" in path:
        return ""
    h = path
    if not _X_HANDLE_RE.fullmatch(h) or h.lower() in _X_RESERVED:
        return ""
    return h


def canonical_x_url(handle) -> str:
    """handle → `https://x.com/<handle>` (twitter.com 금지 규칙). 형식이 아니면 빈칸."""
    h = str(handle or "").strip().lstrip("@")
    if not _X_HANDLE_RE.fullmatch(h) or h.lower() in _X_RESERVED:
        return ""
    return "https://x.com/" + h


def handle_matches_name(handle: str, name: str) -> bool:
    """X handle 이 팀명과 강하게 일치하는가 — 팀 귀속(자동 반영) 전용 보수 규칙.

    - 팀명 norm 이 handle 에 들어 있거나(2자 이상) 그 반대(3자 이상)
    - 팀명의 영문·숫자 토큰(3자 이상)이 handle 에 들어 있음 (예: 原宿YANKEEZ → h_yankeez)
    카나·한자만 있는 팀명은 로마자 변환 없이는 일치를 주장하지 않는다(후보로만).
    """
    h = re.sub(r"[^a-z0-9]", "", str(handle or "").lower())
    if not h:
        return False
    n = norm_name(name)
    if not n:
        return False
    if len(n) >= 2 and n in h:
        return True
    if len(h) >= 3 and h in n:
        return True
    for tok in re.findall(r"[a-z0-9]{3,}", nfkc(name).lower()):
        if tok in h:
            return True
    return False


# --------------------------------------------------------------------------- LivePocket
_LD_BLOCK_RE = re.compile(
    r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I
)
_LP_OFFICIAL_RE = re.compile(
    r'<h3[^>]*class="[^"]*event-detail-link__title[^"]*"[^>]*>\s*オフィシャルリンク\s*</h3>(.*?)</section>',
    re.S,
)
_LP_BTN_RE = re.compile(
    r'<a[^>]*class="[^"]*event-detail-link__button[^"]*"[^>]*href="([^"]+)"', re.S
)
_LP_TEXT_RE = re.compile(r'<a[^>]*class="[^"]*text-link[^"]*"[^>]*href="([^"]+)"', re.S)
_PREF_IN_PARENS_RE = re.compile(r"[（(]((?:東京都|大阪府|愛知県|福岡県|北海道|京都府|兵庫県|"
                                r"神奈川県|埼玉県|千葉県|.{2,3}県))[）)]")


def _strip_query(url: str) -> str:
    u = str(url or "").strip()
    return u.split("?", 1)[0].split("#", 1)[0]


def _classify_link(url: str) -> tuple:
    """(kind, 정규 url) — kind: x | instagram | tiktok | youtube | site | ''"""
    raw = str(url or "").strip()
    if not raw.startswith(("http://", "https://")):
        return "", ""
    u = _strip_query(raw)
    try:
        host = (urlparse(u).hostname or "").lower()
    except Exception:  # noqa: BLE001
        return "", ""
    if host in _X_HOSTS:
        h = x_handle_from_url(u)
        return ("x", "https://x.com/" + h) if h else ("", "")
    if host in ("instagram.com", "www.instagram.com", "m.instagram.com"):
        return "instagram", u
    if host in ("tiktok.com", "www.tiktok.com"):
        return "tiktok", u
    if host in ("youtube.com", "www.youtube.com", "youtu.be"):
        return "youtube", u
    return "site", u


def parse_livepocket_event(html: str) -> dict:
    """LivePocket 이벤트 상세 HTML → 공개 정보만."""
    out = {
        "name": "", "date": "", "venue": "", "pref": "", "base": "",
        "performers": [], "organizer": "",
        "officialLinks": {"x": [], "instagram": [], "tiktok": [], "youtube": [], "site": []},
    }
    t = html or ""
    ld = None
    for m in _LD_BLOCK_RE.finditer(t):
        try:
            doc = json.loads(m.group(1), strict=False)
        except Exception:  # noqa: BLE001
            continue
        if isinstance(doc, dict) and doc.get("@type") == "Event":
            ld = doc
            break
    if ld:
        out["name"] = _clean(ld.get("name") or "")
        out["date"] = str(ld.get("startDate") or "")[:10]
        loc = ld.get("location")
        if isinstance(loc, dict) and loc.get("name"):
            out["venue"] = _clean(loc["name"])
        desc = str(ld.get("description") or "")
        pm = _PREF_IN_PARENS_RE.search(desc)
        if pm:
            out["pref"] = pm.group(1)
        elif desc:
            out["pref"] = pref_from_text(desc)
        perf = ld.get("performer")
        names = []
        for p in (perf if isinstance(perf, list) else [perf] if perf else []):
            raw = ""
            if isinstance(p, dict):
                raw = str(p.get("name") or "")
            elif isinstance(p, str):
                raw = p
            for x in raw.split(" / "):
                x = _clean(x)
                if x and x not in names:
                    names.append(x)
        out["performers"] = names
        org = ld.get("organizer")
        if isinstance(org, dict) and org.get("name"):
            out["organizer"] = _clean(org["name"])
    out["base"] = _PREF_TO_BASE.get(out["pref"], "other" if out["pref"] else venue_base(out["venue"]))
    # オフィシャルリンク
    om = _LP_OFFICIAL_RE.search(t)
    if om:
        blk = om.group(1)
        urls = [_html.unescape(u) for u in _LP_BTN_RE.findall(blk)]
        urls += [_html.unescape(u) for u in _LP_TEXT_RE.findall(blk)]
        for raw in urls:
            kind, cu = _classify_link(raw)
            if not kind:
                continue
            if cu not in out["officialLinks"][kind]:
                out["officialLinks"][kind].append(cu)
    return out


# --------------------------------------------------------------------------- TicketDive
_NEXT_DATA_RE = re.compile(
    r'<script[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>', re.S | re.I
)


def _next_json(html: str):
    m = _NEXT_DATA_RE.search(html or "")
    if not m:
        return None
    try:
        doc = json.loads(m.group(1))
        return doc["props"]["pageProps"]["__superjsonProps"]["json"]
    except Exception:  # noqa: BLE001
        return None


def parse_ticketdive_event(html: str) -> dict:
    """TicketDive 이벤트 상세 HTML → {name, stages:[{venue,date,artists:[[id,name]]}]}."""
    out = {"name": "", "stages": []}
    pp = _next_json(html)
    if not isinstance(pp, dict):
        return out
    ed = pp.get("eventDetail") or {}
    ev = ed.get("event") or {}
    out["name"] = _clean(ev.get("name") or "")
    for st in ed.get("stages") or []:
        if not isinstance(st, dict):
            continue
        venue = ""
        v = st.get("venue")
        if isinstance(v, dict) and v.get("name"):
            venue = _clean(v["name"])
        if not venue:
            venue = _clean(st.get("stageName") or "")
        date = str(st.get("openVenue") or st.get("startStage") or "")[:10]
        artists = []
        for a in st.get("artists") or []:
            if isinstance(a, dict) and a.get("name"):
                artists.append([str(a.get("id") or ""), _clean(a["name"])])
        out["stages"].append({"venue": venue, "date": date, "artists": artists})
    return out


def parse_ticketdive_artist(html: str) -> dict:
    """TicketDive 아티스트 페이지 → {artist:{id,name,createdAt}, related:[{title,date,venue}]}."""
    out = {"artist": {}, "related": []}
    pp = _next_json(html)
    if not isinstance(pp, dict):
        return out
    a = pp.get("artist") or {}
    out["artist"] = {
        "id": str(a.get("id") or ""),
        "name": _clean(a.get("name") or ""),
        "createdAt": str(a.get("createdAt") or ""),
    }
    for r in pp.get("artistRelatedEntryNow") or []:
        if not isinstance(r, dict):
            continue
        out["related"].append({
            "title": _clean(r.get("title") or ""),
            "date": str(r.get("startEventDate") or "")[:10],
            "venue": _clean(r.get("venueName") or ""),
        })
    return out


# --------------------------------------------------------------------------- TIGET
def parse_tiget_performer(payload) -> dict:
    """TIGET `/api/v1/performers/{id}` 응답(JSON dict) → 공개 프로필 값만.

    twitter_accounts 는 표본 116명에서 전원 빈 배열(2026-12-28 실측). 있어도 형식이
    문자열/객체로 섞일 수 있어 url·screen_name·handle 을 모두 받아 정규 X URL 로 바꾼다.
    """
    out = {"id": "", "name": "", "twitterAccounts": [], "description": "",
           "members": [], "eventsLength": 0}
    if not isinstance(payload, dict):
        return out
    d = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    p = (d.get("data") or {}).get("performer") if isinstance(d.get("data"), dict) else None
    if not isinstance(p, dict):
        p = d.get("performer") if isinstance(d.get("performer"), dict) else {}
    if not isinstance(p, dict) or not p:
        return out
    out["id"] = str(p.get("id") or "")
    out["name"] = _clean(p.get("name") or "")
    for acc in p.get("twitter_accounts") or []:
        url = ""
        if isinstance(acc, str):
            url = acc if acc.startswith("http") else canonical_x_url(acc)
        elif isinstance(acc, dict):
            cand = acc.get("url") or acc.get("screen_name") or acc.get("handle") or acc.get("name") or ""
            url = cand if str(cand).startswith("http") else canonical_x_url(cand)
        if url and "twitter.com" in url:
            url = "https://x.com/" + (x_handle_from_url(url) or "")
        if url and url.startswith("https://x.com/") and url not in out["twitterAccounts"]:
            out["twitterAccounts"].append(url)
    vc = ((p.get("view_customization") or {}).get("performer_view_customization") or {})
    out["description"] = _clean(vc.get("description") or "")
    out["members"] = [_clean(m.get("name") if isinstance(m, dict) else m)
                      for m in (p.get("members") or []) if m]
    out["eventsLength"] = int(((p.get("meta") or {}).get("events_length") or 0))
    return out


# --------------------------------------------------------------------------- 출연진 이름 노이즈
_NOISE_NAME_RE = re.compile(
    r"^(その他|他|なし|未定|TBA|秘密|シークレット|シークレットゲスト|スペシャルゲスト|[?？]+|[.。・\-]+)$"
    r"|その他.*出演予定|調整中|未発表|近日発表"
)
# 2026-12-31 아이미 QA 파트 B(남은 P1) — 출연진 자리에 들어오는 메타 행·옷차림 안내·예매 옵션(팀명 아님).
#  · 東京アイドル劇場（アイゲキ） = アイ♥ゲキ 이벤트 시리즈 브랜드명(TicketDive artist 목록 · 高田馬場BSホール 등)
#  · お目当て無し = TicketDive 예매 옵션('お目当て' 지정 없음 · SUGAR☆VEGA.com × SWEET ERROR 2MAN)
#  · 衣装：… = LivePocket 의상 안내('衣装：来年の干支 羊コーデ' 등 — ミニスカポリス 공연에서 '/' 분리로 출연진에 섞임)
_META_PERFORMER_NAMES = frozenset(("東京アイドル劇場（アイゲキ）", "東京アイドル劇場(アイゲキ)", "お目当て無し"))
_META_PERFORMER_PREFIX_RE = re.compile(r"^衣装\s*[：:]")
_GUEST_HINT_RE = re.compile(r"ゲスト|GUEST|guest|MC|DJ|OA|司会|出演者")


def is_noise_performer(name: str) -> bool:
    """출연진 이름 자리에 들어온 안내문·플레이스홀더(팀명 아님)."""
    s = nfkc(name).strip()
    if not s or len(s) > 60:
        return True
    if s in _META_PERFORMER_NAMES or _META_PERFORMER_PREFIX_RE.match(s):
        return True
    if _NOISE_NAME_RE.search(s):
        return True
    return False


def looks_like_guest_or_member(name: str) -> bool:
    """개인명·게스트 표기 힌트 — 후보에서 '확인 필요'로만 두기 위한 라벨."""
    s = nfkc(name)
    return bool(_GUEST_HINT_RE.search(s)) or bool(re.search(r"[（(].+[）)]", s))
