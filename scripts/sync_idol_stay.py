#!/usr/bin/env python3
"""아이돌 공연 × 숙소 — Nook 빈방 자동 계산 → data/idol_availability.json + idol-stay.html.

입력
  data/idol_events.json            공연 일정 원장 (손으로 큐레이션한 공개용. 호실 번호·iCal 주소 없음)
  config/nook_listings.json        방 설정 (slug·공개명·공개 Airbnb URL)
  config/idol_stay_template.html   페이지 틀 (<!--IDOL_CARDS--> 자리에 카드 생성)

출력
  data/idol_availability.json      공연별 빈방 상태·예약 링크
  data/idol_events_auto.json       아메무라 라이브하우스(DROP · BEYOND) 공식 스케줄 자동 수집분
  idol-stay.html                   정적 페이지 (수동 일정 + 자동 수집 일정 카드)

빈방 출처 (우선순위)
  1) ics : GOOGLE_SA_JSON 비밀값으로 비공개 시트 'Nook 달력 ics 설정'의 ics 탭을 읽어
           각 리스팅 iCal을 직접 받아 계산한다. 3개월 시트 창 밖의 3~4월 일정까지 정확하다.
           토큰·iCal 읽기는 scripts/sync_blog_calendar.py 의 함수를 그대로 재사용한다.
  2) csv : 공개 시트 'Nook 예약가능일'의 gviz CSV(링크 열람 전용)를 읽어 계산한다.
           시트 창(이번 달 1일~다다음 달 말일) 밖 날짜는 unknown 으로 남긴다.

라이브하우스 자동 수집 (선택, 기본 켜짐 · IDOL_LIVEHOUSE=0 이면 끔)
  미국村 DROP(clubdrop.jp) · BEYOND(beyond-osaka.jp) 공식 월별 달력 페이지를 HTTP GET으로 읽어
  날짜·공연명을 뽑는다. 실패(타임아웃·구조 변경)하면 직전 data/idol_events_auto.json 을 그대로 두고
  수동 일정만으로 계속 진행한다. 수동 일정과 날짜·공연명이 겹치는 항목은 자동 수집에서 뺀다.

공개 안전 규칙
  출력(JSON·HTML)에는 공개명(누쿠하우스 1~5)·slug·공개 Airbnb URL만 쓴다.
  호실 번호(내부 room 값)와 .ics 주소는 절대 넣지 않으며, 쓰기 전에 검사해 위반이면 멈춘다.

환경변수
  IDOL_SOURCE     auto(기본) | ics | csv
  IDOL_LIVEHOUSE  1(기본) | 0 — 라이브하우스 자동 수집 끄기
  IDOL_SRC_<KEY>=0 아이돌 소스별 끄기 (CLUBDROP·BEYOND·VARON·ZEELA·VIJON·BANGBOO·ZIRCO·DESEO·CREATO·SELENE·REVOICE)
  IDOL_PORTAL     1(기본) | 0 — 전국 포털(アイドル現場·アイドルライブポータル·IDOL Watch) 수집 끄기
  IDOL_PORTAL_HOURS 캐시 주기(시간, 기본 12 · 하루 1~2회)  IDOL_PORTAL_DAYS 앞으로 며칠(기본 14)
  IDOL_PORTAL_REGIONS 기본 osaka,kobe,tokyo  IDOL_PORTAL_<NAME>=0 소스별 끄기  IDOL_PORTAL_FORCE=1 캐시 무시
  IDOL_GATE_MINUTES  같은 실행을 건너뛸 최소 간격(분, 기본 25 · 0=게이트 없음)
  IDOL_FORCE=1    게이트 무시
  IDOL_USE_SNAPSHOT=1 네트워크 수집 없이 저장된 자동 수집 스냅샷(idol_events_auto.json)만으로 재생성
  IDOL_KOREA_EVENTS=0 🇰🇷 서울·부산 K-POP 시범 일정(data/idol_korea_events.json) 빼기
  IDOL_KOREA_AUTO=0 한국 K-POP 자동 수집(Ticketlink·NOL·KSPO·INSPIRE → data/idol_korea_auto.json) 빼기
  IDOL_KOREA_AUTO_HOURS 캐시 주기(시간, 기본 24)  IDOL_KOREA_AUTO_FORCE=1 캐시 무시하고 다시 수집
  IDOL_H1_EVENTS=0 2027년 2~6월 확정 대형 공연(data/idol_2027_h1_events.json) 빼기
  IDOL_FESTIVALS_EVENTS=0 2026년 12월~2027년 6월 확정 페스티벌(data/idol_festivals.json) 빼기
  GOOGLE_SA_JSON  서비스 계정 키 JSON (Secret) — ics 모드에 필요
  OSHISTE_SKIP_POSTER_COLLECT=1 포스터 증분 자동 수집(POSTER_COLLECT 훅) 끄기 — 기본 켜짐
  DRY_RUN=1       파일을 쓰지 않고 결과만 출력

종료코드: 0 정상 / 2 설정·원본 실패 / 3 파일 쓰기 실패
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import html
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from urllib.parse import quote, unquote

from idol_ja_ko import ja_to_ko, has_ja, has_ko
import idol_extra_sources as extra_sources
import event_goods_prices as goods_prices
import oshiste_landing
import oshiste_free_live
import oshiste_event_end
from oshiste_event_patches import EVENT_FIELD_PATCHES, apply_event_patches  # noqa: F401 - 재노출(테스트·호출부)
import oshiste_rookies
import oshiste_sitemap
import idol_teams_web
import idol_member_web
import build_team_ids
import team_ids
import check_team_ids

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

JST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (compatible; idol-stay-sync/1.0)"
# 출연진(lineup) 최대 길이 (2026-12-29 라운드9) — [:30]/[:60] 하드캡으로 대형 페스 출연진이 잘리지 않게
# 200팀까지 보존한다. idol_extra_sources.LINEUP_MAX 와 같은 값(두 모듈 공통 규약, 회귀 테스트 test_round9_merge.py).
LINEUP_MAX = 200

EVENTS_PATH = os.path.join(BASE, "data", "idol_events.json")
CONFIG_PATH = os.path.join(BASE, "config", "nook_listings.json")
TEMPLATE_PATH = os.path.join(BASE, "config", "idol_stay_template.html")
OUT_JSON = os.path.join(BASE, "data", "idol_availability.json")
OUT_HTML = os.path.join(BASE, "idol-stay.html")
# 내 원정 플래너(planner.html)가 localStorage 찜(fav:<id>)을 달력·겹침 경고·체크리스트로
# 보여 줄 때 쓰는 경량 공개 색인. 무거운 idol-stay.html(5MB+)을 다시 받지 않게 한다.
OUT_PLANNER_JSON = os.path.join(BASE, "data", "idol_planner_events.json")
# 2027-01-02 Phase 3 — planner.js 전용 웹 사본(플래너가 읽는 22필드만). 원본은 스크립트 7종이 계속 쓴다.
OUT_PLANNER_WEB_JSON = os.path.join(BASE, "data", "idol_planner_events_web.json")
# 🔥 주목 공연 TOP 10(top.html) — data/idol_planner_events.json 에서 공개 규칙으로 자동 선정.
OUT_TOP10_JSON = os.path.join(BASE, "data", "oshiste_top10.json")
# 🛍️ 공연별 물판·체키·특전권 가격(data/event_goods_prices.json) — 공식 티켓·상세 페이지 본문에서만 추출.
GOODS_PRICES_PATH = os.path.join(BASE, "data", "event_goods_prices.json")
# 정적 공개 페이지(회장 가이드·주목 TOP 10)와 공개 JSON 구조화 데이터
OUT_TOP_HTML = os.path.join(BASE, "top.html")
OUT_VENUES_HTML = os.path.join(BASE, "venues.html")
# 광고·홍보 페이지(ads.html)의 '지금 오시스테의 규모' 통계 카드 — 매 sync마다 공개 수치로 맞춘다.
OUT_ADS_HTML = os.path.join(BASE, "ads.html")
VENUE_GUIDES_PATH = os.path.join(BASE, "data", "venue_guides.json")
SITE_BASE_URL = "https://oshiste.com/"
AUTO_EVENTS_PATH = os.path.join(BASE, "data", "idol_events_auto.json")
# 팬 제보(운영 확인 反映済) 공연 — scripts/apply_submissions.py 가 쓴다.
USER_EVENTS_PATH = os.path.join(BASE, "data", "idol_events_user.json")
# 🇰🇷 서울·부산 K-POP 공연 시범 일정 (손 큐레이션 · nook=false · region=korea → availability na)
KOREA_EVENTS_PATH = os.path.join(BASE, "data", "idol_korea_events.json")
# 🇰🇷 한국 K-POP 자동 수집분(Ticketlink·NOL·KSPO·INSPIRE, 24h TTL 캐시) — 손 정본과 별도 파일.
KOREA_AUTO_PATH = os.path.join(BASE, "data", "idol_korea_auto.json")
# 2027년 2~6월 확정 대형 공연 110건 (원본 스키마: artistKo/artistJa/titleKo/titleJa/venueKo/venueJa/targetType)
H1_EVENTS_PATH = os.path.join(BASE, "data", "idol_2027_h1_events.json")
# 2026년 12월~2027년 6월 확정 페스티벌 39건 (format: "fes" 명시 · 원본 스키마는 h1과 호환)
FESTIVALS_PATH = os.path.join(BASE, "data", "idol_festivals.json")

CAT_LABEL = {"kpop": "K-POP", "jidol": "일본 아이돌", "chika": "지하아이돌", "artist": "아티스트", "oshi": "오시카츠"}
DOW = ["월", "화", "수", "목", "금", "토", "일"]

# 라이브하우스 공식 월별 달력 (같은 CMS 템플릿: <td data-date="YYYYMMDD"> 안에
# <a class="schedule schedule_category_N subject">공연명</a>). night 표시 이벤트는 뺀다.
LIVEHOUSES = (
    {"key": "clubdrop", "name": "アメリカ村 DROP", "venue": "아메리카무라 DROP",
     "calendar_url": "https://www.clubdrop.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://www.clubdrop.jp/schedule/detail/"},
    {"key": "beyond", "name": "アメリカ村 BEYOND", "venue": "아메리카무라 BEYOND",
     "calendar_url": "https://www.beyond-osaka.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://www.beyond-osaka.jp/schedule/detail/"},
    # 같은 CMS(ベースオントップ) 계열 오사카 라이브하우스. 아이돌 키워드가 있는 공연만 거른다.
    {"key": "varon", "name": "心斎橋VARON", "venue": "신사이바시 VARON", "keyword_filter": True,
     "area_ko": "신사이바시", "region_label": "신사이바시", "search_query": "Shinsaibashi Osaka Japan",
     "calendar_url": "http://osaka-varon.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "http://osaka-varon.jp/schedule/detail/"},
    {"key": "zeela", "name": "梅田Zeela", "venue": "우메다 Zeela", "keyword_filter": True,
     "area_ko": "우메다", "region_label": "우메다", "search_query": "Umeda Osaka Japan",
     "calendar_url": "http://osaka-zeela.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "http://osaka-zeela.jp/schedule/detail/"},
    {"key": "vijon", "name": "北堀江club vijon", "venue": "기타호리에 club vijon", "keyword_filter": True,
     "area_ko": "기타호리에", "region_label": "기타호리에", "search_query": "Kitahorie Osaka Japan",
     "calendar_url": "http://vijon.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "http://vijon.jp/schedule/detail/"},
    {"key": "bangboo", "name": "梅田BANGBOO", "venue": "우메다 BANGBOO", "keyword_filter": True,
     "area_ko": "우메다", "region_label": "우메다", "search_query": "Umeda Osaka Japan",
     "calendar_url": "https://bangboo.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://bangboo.jp/schedule/detail/"},
    # === 도쿄 지하아이돌 A급 라이브하우스 5곳 (2026-12-27 확장) ===
    # 오사카 6곳과 달리 region="tokyo"·regionLabel="도쿄·요코하마"·nook=False 로 분류하고,
    # 회장마다 CMS 가 달라 parser 로 파서를 고른다(bassontop=오사카 6곳과 같은 CMS).
    # 新宿Zirco Tokyo — 오사카 Bass On Top CMS 와 100% 같은 달력/상세 구조.
    {"key": "zirco", "name": "新宿Zirco Tokyo", "venue": "신주쿠 Zirco Tokyo", "venue_ja": "新宿Zirco Tokyo",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "신주쿠", "search_region": "tokyo",
     "search_query": "Shinjuku Tokyo Japan", "parser": "bassontop",
     "auto_tour": "신주쿠 Zirco Tokyo 공식 스케줄", "auto_tour_ja": "新宿Zirco Tokyo 公式スケジュール",
     "calendar_url": "https://www.zirco-tokyo.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://www.zirco-tokyo.jp/schedule/detail/"},
    # SHIBUYA DESEO — 월 페이지 안에 출연진·시간·가격·티켓 링크까지 있어 상세 요청 없이 파싱한다.
    {"key": "deseo", "name": "SHIBUYA DESEO", "venue": "시부야 DESEO", "venue_ja": "SHIBUYA DESEO",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "시부야", "search_region": "tokyo",
     "search_query": "Shibuya Tokyo Japan", "parser": "deseo", "detail_mode": "month",
     "auto_tour": "시부야 DESEO 공식 스케줄", "auto_tour_ja": "SHIBUYA DESEO 公式スケジュール",
     "calendar_url": "http://www.deseo.co.jp/schedule/{year}-{month:02d}"},
    # 恵比寿CreAto · 白金高輪SELENE b2 — 같은 CMS(월 캘린더 index.html?y=&m= + 상세 events/index.html?r=).
    {"key": "creato", "name": "恵比寿CreAto", "venue": "에비스 CreAto", "venue_ja": "恵比寿CreAto",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "에비스", "search_region": "tokyo",
     "search_query": "Ebisu Tokyo Japan", "parser": "creato", "base_url": "https://www.creato.bz",
     "auto_tour": "에비스 CreAto 공식 스케줄", "auto_tour_ja": "恵比寿CreAto 公式スケジュール",
     "calendar_url": "https://www.creato.bz/schedule/index.html?y={year}&m={month}"},
    {"key": "selene", "name": "白金高輪SELENE b2", "venue": "시로카네다카나와 SELENE b2", "venue_ja": "白金高輪SELENE b2",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "시로카네다카나와", "search_region": "tokyo",
     "search_query": "Shirokane Takanawa Tokyo Japan", "parser": "creato", "base_url": "https://www.selene.studio",
     "auto_tour": "시로카네다카나와 SELENE b2 공식 스케줄", "auto_tour_ja": "白金高輪SELENE b2 公式スケジュール",
     "calendar_url": "https://www.selene.studio/hall/schedule/index.html?y={year}&m={month}"},
    # 池袋リヴォイス(Re:voice) — WordPress 월별 목록 + 상세(post-NN)에 출연진·티켓 링크.
    {"key": "revoice", "name": "池袋リヴォイス", "venue": "이케부쿠로 Re:voice", "venue_ja": "池袋リヴォイス",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "이케부쿠로", "search_region": "tokyo",
     "search_query": "Ikebukuro Tokyo Japan", "parser": "revoice",
     "auto_tour": "이케부쿠로 Re:voice 공식 스케줄", "auto_tour_ja": "池袋リヴォイス 公式スケジュール",
     "calendar_url": "https://re-voice.tokyo/schedule/month/{year}-{month:02d}/"},
    # === 도쿄 지하아이돌 A급 라이브하우스 11곳 (2026-12-27 2차 대확장) ===
    # 1) Bass On Top CMS 3곳 — 오사카 6곳·新宿Zirco 와 같은 달력/상세 파서(기본 parser=bassontop).
    #    밴드·클럽 공연이 섞이므로 오사카 Bass On Top 4곳처럼 제목 아이돌 키워드 필터(keyword_filter)를 건다.
    {"key": "deepa", "name": "大塚Deepa", "venue": "오츠카 Deepa", "venue_ja": "大塚Deepa",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "오츠카", "search_region": "tokyo",
     "search_query": "Otsuka Tokyo Japan", "parser": "bassontop", "keyword_filter": True,
     "auto_tour": "오츠카 Deepa 공식 스케줄", "auto_tour_ja": "大塚Deepa 公式スケジュール",
     "calendar_url": "https://www.otsukadeepa.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://www.otsukadeepa.jp/schedule/detail/"},
    {"key": "seata", "name": "吉祥寺CLUB SEATA", "venue": "키치조지 CLUB SEATA", "venue_ja": "吉祥寺CLUB SEATA",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "키치조지", "search_region": "tokyo",
     "search_query": "Kichijoji Tokyo Japan", "parser": "bassontop", "keyword_filter": True,
     "auto_tour": "키치조지 CLUB SEATA 공식 스케줄", "auto_tour_ja": "吉祥寺CLUB SEATA 公式スケジュール",
     "calendar_url": "https://seata.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://seata.jp/schedule/detail/"},
    {"key": "vampkin", "name": "浅草VAMPKIN", "venue": "아사쿠사 VAMPKIN", "venue_ja": "浅草VAMPKIN",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "아사쿠사", "search_region": "tokyo",
     "search_query": "Asakusa Tokyo Japan", "parser": "bassontop", "keyword_filter": True,
     "auto_tour": "아사쿠사 VAMPKIN 공식 스케줄", "auto_tour_ja": "浅草VAMPKIN 公式スケジュール",
     "calendar_url": "https://vampkin.jp/schedule/calendar/{year}/{month:02d}/",
     "detail_base": "https://vampkin.jp/schedule/detail/"},
    # 2) AKIBAカルチャーズ劇場 — 공식 사이트가 map.pigoo.jp JSON API 로 일정을 그린다(1요청, 전부 아이돌).
    {"key": "akibacultures", "name": "AKIBAカルチャーズ劇場", "venue": "아키하바라 AKIBAカルチャーズ劇場",
     "venue_ja": "AKIBAカルチャーズ劇場",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "아키하바라", "search_region": "tokyo",
     "search_query": "Akihabara Tokyo Japan", "parser": "pigoo", "detail_mode": "month",
     "single_url": "https://map.pigoo.jp/events/get/list.json?limit=100&place_id=35",
     "auto_tour": "AKIBAカルチャーズ劇場 공식 스케줄", "auto_tour_ja": "AKIBAカルチャーズ劇場 公式スケジュール",
     "calendar_url": "https://akibalive.jp/schedule/"},
    # 3) LD&K WordPress 2곳 — 월 페이지(/YYYY/MM/) + /page/N/ 페이지네이션(월 페이지에 10건씩).
    {"key": "shangrila", "name": "下北沢シャングリラ", "venue": "시모키타자와 샹그리라", "venue_ja": "下北沢シャングリラ",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "시모키타자와", "search_region": "tokyo",
     "search_query": "Shimokitazawa Tokyo Japan", "parser": "ldk", "detail_mode": "month",
     "auto_tour": "시모키타자와 シャングリラ 공식 스케줄", "auto_tour_ja": "下北沢シャングリラ 公式スケジュール",
     "calendar_url": "https://www.shan-gri-la.jp/tokyo/{year}/{month:02d}/"},
    {"key": "starlounge", "name": "渋谷Star Lounge", "venue": "시부야 Star Lounge", "venue_ja": "渋谷Star Lounge",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "시부야", "search_region": "tokyo",
     "search_query": "Shibuya Tokyo Japan", "parser": "ldk", "detail_mode": "month",
     "auto_tour": "시부야 Star Lounge 공식 스케줄", "auto_tour_ja": "渋谷Star Lounge 公式スケジュール",
     "calendar_url": "https://starlounge.jp/{year}/{month:02d}/"},
    # 4) 大塚Hearts Next · 大塚Hearts + — 같은 WordPress 목록 테마(월 페이지 ?y=&m=, div.liveSpec).
    {"key": "heartsnext", "name": "大塚Hearts Next", "venue": "오츠카 Hearts Next", "venue_ja": "大塚Hearts Next",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "오츠카", "search_region": "tokyo",
     "search_query": "Otsuka Tokyo Japan", "parser": "hearts", "detail_mode": "month",
     "auto_tour": "오츠카 Hearts Next 공식 스케줄", "auto_tour_ja": "大塚Hearts Next 公式スケジュール",
     "calendar_url": "https://hearts-web.net/next/live-schedule/?y={year}&m={month:02d}"},
    {"key": "heartsplus", "name": "大塚Hearts +", "venue": "오츠카 Hearts +", "venue_ja": "大塚Hearts +",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "오츠카", "search_region": "tokyo",
     "search_query": "Otsuka Tokyo Japan", "parser": "hearts", "detail_mode": "month",
     "auto_tour": "오츠카 Hearts + 공식 스케줄", "auto_tour_ja": "大塚Hearts+ 公式スケジュール",
     "calendar_url": "https://hearts-web.net/plus/live-schedule/?y={year}&m={month:02d}"},
    # 5) 新宿MARZ · GRIT at Shibuya · 秋葉原CLUB GOODMAN — 같은 omatsuri 플랫폼(events?date=YYYY/MM).
    {"key": "marz", "name": "新宿MARZ", "venue": "신주쿠 MARZ", "venue_ja": "新宿MARZ",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "신주쿠", "search_region": "tokyo",
     "search_query": "Shinjuku Tokyo Japan", "parser": "omatsuri", "base_url": "https://www.marz.jp",
     "detail_mode": "month",
     "auto_tour": "신주쿠 MARZ 공식 스케줄", "auto_tour_ja": "新宿MARZ 公式スケジュール",
     "calendar_url": "https://www.marz.jp/events?date={year}%2F{month:02d}"},
    {"key": "grit", "name": "GRIT at Shibuya", "venue": "GRIT at Shibuya", "venue_ja": "GRIT at Shibuya",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "시부야", "search_region": "tokyo",
     "search_query": "Shibuya Tokyo Japan", "parser": "omatsuri", "base_url": "https://grit-live.jp",
     "detail_mode": "month", "keyword_filter": True,
     "auto_tour": "GRIT at Shibuya 공식 스케줄", "auto_tour_ja": "GRIT at Shibuya 公式スケジュール",
     "calendar_url": "https://grit-live.jp/events?date={year}%2F{month:02d}"},
    {"key": "goodman", "name": "秋葉原CLUB GOODMAN", "venue": "아키하바라 CLUB GOODMAN", "venue_ja": "秋葉原CLUB GOODMAN",
     "region": "tokyo", "region_label": "도쿄·요코하마", "area_ko": "아키하바라", "search_region": "tokyo",
     "search_query": "Akihabara Tokyo Japan", "parser": "omatsuri", "base_url": "https://club.goodman2020.com",
     "detail_mode": "month", "keyword_filter": True,
     "auto_tour": "아키하바라 CLUB GOODMAN 공식 스케줄", "auto_tour_ja": "秋葉原CLUB GOODMAN 公式スケジュール",
     "calendar_url": "https://club.goodman2020.com/events?date={year}%2F{month:02d}"},
)
LIVEHOUSE_BY_KEY = {v["key"]: v for v in LIVEHOUSES}

# 팀 이름 약칭 → 정본 이름. 이름 정규화(_norm_name: NFKC·소문자·문자/숫자만)만으로는
# 다른 약칭(カラスク·サクハナ 등)을 정본과 잇지 못해 수동 표만 둔다. 오탐 병합이 없도록
# 널리 쓰이는 축약만 넣는다.
TEAM_ALIASES = {
    "カラスク": "カラフルスクリーム",
    "からすく": "カラフルスクリーム",
    "サクハナ": "サクヤコノハナ",
    "さくはな": "サクヤコノハナ",
}

# 2026-12-29 라운드6 스캔 — 이름 변형·공식 멤버 목록·スプラウト学園 研修生 별칭 37건의 수동 alias → 정본 매핑.
# 정본 프로필 aliases 와 같은 값(이중 안전장치) — build_teams_doc 은 TEAM_ALIASES 를 먼저 읽는다.
#  · 이름 변형 22: 표기 오타·약칭·旧名 병기 등 공식 확인분(근거는 data/idol_team_profiles.json aliases·evidence)
#  · 공식 멤버 목록 11: RAD SUPERIORS 5(ANJU·YUI·YURI·SARA·COCO) · Sakura Bloom Superiors 4(miko·sa-ra·sana·cocco)
#    · the Nulls 1(にべ子) · ハイシーユース 1(久保田もも)
#  · スプラウト学園 研修生 4: あかり·いちの·かな·すいね
#  · Lua-flory: 공식 표기 Lua-flory(LivePocket 2026-06-02 デビューライブ·12/31 라인업) —
#    정본 프로필의 오타 이름을 Lua-fllory → Lua-flory 로 정정하고, Lua-fllory 를 별칭으로 둔다.
TEAM_ALIASES.update({
    "Highspec BaKa": "Highspec Ba【Z∞】Ka",
    "Lily's Dolls": "Lily's Doll",
    "Lua-fllory": "Lua-flory",  # 정본명 오타 정정(공식 Lua-flory) — 기존 Lua-fllory 가 별칭
    "LってなんのLですか？": "Lって何のLですか？",
    "Maid in Maiden": "Made in Maiden",
    "Misty Serena": "Misty Syrena",
    "MyDearDalrin'": "MyDearDarlin’",
    "PUREMOROH": "PUREMORPH",
    "ROY Limited GIIRFRIEND": "ROY Limited GIRLFRIEND",
    "SOCIALxMATCH": "SOCIAL×MATCH",
    "USHIMITSU": "丑03-USHIMITSU-",
    "スパンコールグットタイムズ": "スパンコールグッドタイムズ",
    "僕が見たかった⻘空(⻘空組)": "僕が見たかった青空",
    "僕と契約して共依存してよ…": "僕と契約して狂依存してよ…",
    "大阪☆春夏秋冬": "新章 大阪☆春夏秋冬",
    "あおぞらをきみに": "あおぞらをキミに",
    "あかぎ団-AKAGIDAN-": "あかぎ団",
    "泡沫リリックス(泡沫Lyrics)": "泡沫リリックス",
    "ЯiＭ:MiR(リムミル)": "ЯiM:MiR",
    "FLORERISA(ex.elseed)": "FLORERISA",
    "AVAM(ex.MiKiOdA IDOL PROJECT)": "AVAM",
    "RURU:MERRY(ex.グラたまneo)": "RURU:MERRY",
    "ANJU(RAD SUPERIORS)": "RAD SUPERIORS",
    "YUI(RAD SUPERIORS)": "RAD SUPERIORS",
    "YURI(RAD SUPERIORS)": "RAD SUPERIORS",
    "SARA(RAD SUPERIORS)": "RAD SUPERIORS",
    "COCO(RAD SUPERIORS)": "RAD SUPERIORS",
    "miko(Sakur Bloom Superiors)": "Sakura Bloom Superiors",
    "sa-ra(Sakur Bloom Superiors)": "Sakura Bloom Superiors",
    "sana(Sakur Bloom Superiors)": "Sakura Bloom Superiors",
    "cocco(Sakur Bloom Superiors)": "Sakura Bloom Superiors",
    "にべ子（the Nulls）": "the Nulls",
    "久保田もも(ハイシーユース)": "ハイシーユース",
    "あかり(スプラウト学園)": "スプラウト学園",
    "いちの(スプラウト学園)": "スプラウト学園",
    "かな(スプラウト学園)": "スプラウト学園",
    "すいね(スプラウト学園)": "スプラウト学園",
})
# 2026-12-29 라운드8 스캔 — 별칭 high 8(그룹+멤버 동시 라인업) + 표기 변형 6 → 정본 별칭(수동).
# 정본 프로필 aliases 와 같은 값(이중 안전장치). AUTO_ALIAS_SOLO_RISK·AUTO_ALIAS_R4_HELD 는 자동 승격 방지용이라
# 그대로 두고(수동 별칭이 우선), AUTO_ALIAS_DENY 에서는 승격된 葉月(...) 표기만 뺀다.
TEAM_ALIASES.update({
    # high 8 — 같은 이벤트 라인업에 그룹과 멤버 이름이 함께 등장
    "百田夏菜子": "ももいろクローバーZ",
    "玉井詩織": "ももいろクローバーZ",
    "佐々木彩夏": "ももいろクローバーZ",
    "高城れに": "ももいろクローバーZ",
    "芹澤優": "i☆Ris",
    "梅山恋和": "ケセラブルー",
    "石田晴香": "unFinale Tokyo",
    "藤江れいな": "unFinale Tokyo",
    # 표기 변형 6 — 괄호 주석·역할 접두어·기간 한정 편성 제거
    "IVY(アイドル)": "IVY",
    "暁みゆ（From.リベルナント）": "リベルナント",
    "オープニングアクト：BLUE DAYS CLUB": "BLUE DAYS CLUB",
    "大阪24区ガールズ～2027お正月特別編成～": "大阪24区ガールズ",
    "葉月(色彩RECORDS大阪/82回目の終身刑)": "82回目の終身刑",
    "[Guest] ちっぽけほのか": "ちっぽけほのか",
})
# 2026-12-29 라운드9 스캔 — 별칭 high 10건(랭킹 data/idol_member_followers.json members[].team 으로 소속 확정).
# R4_HELD 로 자동 승격이 막혀 있던 10건만 수동 승격 — AUTO_ALIAS_R4_HELD 에서 이 10개만 해제한다.
# 정본 프로필 aliases 와 같은 값(이중 안전장치).
TEAM_ALIASES.update({
    "こんちゃん": "MØZU",
    "たくみん": "diabell",
    "ふゆみ": "#Luvless",
    "み～こ": "終幕劇場",
    "めあり": "ゆるめるモ！",
    "半澤みよこ": "レプスルプス",
    "南歩唯": "アイビーの咲く頃に",
    "成瀬るな": "ステラリオン",
    "星奈れい": "すてねこキャッツ",
    "橘こよい": "4次元コンパス",
})
# 2026-12-29 라운드9 — 신규 프로필 3그룹(SIR·天神娘·CoCoRo学園)의 멤버 표기 별칭 행 연결.
TEAM_ALIASES.update({
    "夢乃ふう(SIR)": "SIR",
    "安井京香(SIR)": "SIR",
    "島咲舞(SIR)": "SIR",
    "星科さや(SIR)": "SIR",
    "桜ののは(SIR)": "SIR",
    "相川仁奈(SIR)": "SIR",
    "高橋しよは(SIR)": "SIR",
    "野々下璃子(天神娘)": "天神娘",
    "白鳥さき(CoCoRo学園)": "CoCoRo学園",
})
# 2026-12-29 라운드10 스캔 — 별칭 high 7건(표기 차이 2 · 신규 프로필 의존 5).
# 정본 프로필 aliases 와 같은 값(이중 안전장치·수동 별칭이 자동 규칙보다 우선).
#  · HANA(B-RAVE所属ガールズグループ) → HANA 는 유키 b7e97104 에서 이미 프로필 aliases·별칭 행(aliasOf HANA)으로 연결돼
#    있으므로 프로필 aliases 는 중복 추가하지 않고 TEAM_ALIASES 에만 같은 값을 명시한다(이중 안전장치).
TEAM_ALIASES.update({
    "感情線は時を越えて": "感情線は時をこえて",
    "宮原あこ(立花あこ(ex.ひめもすオーケストラ))": "泡沫パーティーズ",
    "HANA(B-RAVE所属ガールズグループ)": "HANA",
    "佐野晶哉": "Aぇ! group",
    "小島健": "Aぇ! group",
    "末澤誠也": "Aぇ! group",
    "正門良規": "Aぇ! group",
})
# 2026-12-29 라운드11 스캔 — 별칭 high 156건(39그룹) + 신규 프로필 의존 별칭 3건.
#  정본 프로필 aliases 와 같은 값(이중 안전장치 — 수동 별칭이 자동 규칙·자동 별칭보다 우선).
#   · 櫻坂46 멤버 29명(田村保乃 卒業コンサート 라인업 개인명) → 사쿠라자카46 (櫻坂46)
#   · Hello! Project 2027 Winter「Crossroads」 30명(ロージークロニクル·Juice=Juice·BEYOOOOONDS·OCHA NORMA) → 각 그룹
#   · 그룹 주최 공연 라인업의 멤버 개인명(こみっきゅおん!·HzMe·Merry BAD TUNE.·アイドルカレッジ·クマリデパート 등) → 각 그룹
#   · 표기 변형·괄호 그룹명 일치(脳内パステル·ちょこみんと·ジエメイ·GΛLNØA 등) · 신규 프로필: spinel→つぶつぶ★DOLL · Not Found·by standard→EBiDAN NEXT
TEAM_ALIASES.update({
    "上村麗菜": "ロージークロニクル",
    "吉田姫杷": "ロージークロニクル",
    "小野田華凜": "ロージークロニクル",
    "島川波菜": "ロージークロニクル",
    "村越彩菜": "ロージークロニクル",
    "松原ユリヤ": "ロージークロニクル",
    "植村葉純": "ロージークロニクル",
    "橋田歩果": "ロージークロニクル",
    "相馬優芽": "ロージークロニクル",
    "入江里咲": "Juice=Juice",
    "川嶋美楓": "Juice=Juice",
    "有澤一華": "Juice=Juice",
    "林仁愛": "Juice=Juice",
    "江端妃咲": "Juice=Juice",
    "石山咲良": "Juice=Juice",
    "遠藤彩加里": "Juice=Juice",
    "大坪茉乃": "BEYOOOOONDS",
    "小島はな": "BEYOOOOONDS",
    "小林萌花": "BEYOOOOONDS",
    "平井美葉": "BEYOOOOONDS",
    "杉山結菜": "BEYOOOOONDS",
    "江口紗耶": "BEYOOOOONDS",
    "清野桃々姫": "BEYOOOOONDS",
    "西田汐里": "BEYOOOOONDS",
    "中山夏月姫": "OCHA NORMA",
    "広本瑠璃": "OCHA NORMA",
    "斉藤円香": "OCHA NORMA",
    "窪田七海": "OCHA NORMA",
    "米村姫良々": "OCHA NORMA",
    "西﨑美空": "OCHA NORMA",
    "中嶋優月": "사쿠라자카46 (櫻坂46)",
    "石森璃花": "사쿠라자카46 (櫻坂46)",
    "大園玲": "사쿠라자카46 (櫻坂46)",
    "藤吉夏鈴": "사쿠라자카46 (櫻坂46)",
    "村井優": "사쿠라자카46 (櫻坂46)",
    "小田倉麗奈": "사쿠라자카46 (櫻坂46)",
    "中川智尋": "사쿠라자카46 (櫻坂46)",
    "勝又春": "사쿠라자카46 (櫻坂46)",
    "遠藤理子(櫻坂46)": "사쿠라자카46 (櫻坂46)",
    "山下瞳月": "사쿠라자카46 (櫻坂46)",
    "田村保乃": "사쿠라자카46 (櫻坂46)",
    "谷口愛季": "사쿠라자카46 (櫻坂46)",
    "森田ひかる": "사쿠라자카46 (櫻坂46)",
    "守屋麗奈": "사쿠라자카46 (櫻坂46)",
    "幸阪茉里乃": "사쿠라자카46 (櫻坂46)",
    "山川宇衣": "사쿠라자카46 (櫻坂46)",
    "稲熊ひな": "사쿠라자카46 (櫻坂46)",
    "山田桃実": "사쿠라자카46 (櫻坂46)",
    "村山美羽": "사쿠라자카46 (櫻坂46)",
    "遠藤光莉": "사쿠라자카46 (櫻坂46)",
    "松本和子(櫻坂46)": "사쿠라자카46 (櫻坂46)",
    "的野美青": "사쿠라자카46 (櫻坂46)",
    "浅井恋乃未": "사쿠라자카46 (櫻坂46)",
    "山﨑天": "사쿠라자카46 (櫻坂46)",
    "向井純葉": "사쿠라자카46 (櫻坂46)",
    "大沼晶保": "사쿠라자카46 (櫻坂46)",
    "佐藤愛桜": "사쿠라자카46 (櫻坂46)",
    "小島凪紗": "사쿠라자카46 (櫻坂46)",
    "目黒陽色": "사쿠라자카46 (櫻坂46)",
    "四宮るな": "こみっきゅおん!",
    "石浜もも": "こみっきゅおん!",
    "塩崎なづな": "こみっきゅおん!",
    "花咲みゆ": "こみっきゅおん!",
    "松永すみな": "こみっきゅおん!",
    "月城はるの": "こみっきゅおん!",
    "三浦翠": "HzMe",
    "小熊来実": "HzMe",
    "伊波凛(聖山倫加)": "HzMe",
    "藤井優衣": "HzMe",
    "橋本美桜": "HzMe",
    "早川渚紗": "HzMe",
    "三倉みく": "Merry BAD TUNE.",
    "久留あずさ": "Merry BAD TUNE.",
    "柊木あいな": "Merry BAD TUNE.",
    "森乃ゆめは": "Merry BAD TUNE.",
    "星島ゆい": "Merry BAD TUNE.",
    "平澤芽衣": "THE ORCHESTRA TOKYO",
    "流川乃莉子": "THE ORCHESTRA TOKYO",
    "裕木真生": "THE ORCHESTRA TOKYO",
    "市川ここ": "Lunaria",
    "新名まひる": "Lunaria",
    "橘花ひかり": "Lunaria",
    "穂果ゆな": "Lunaria",
    "平野七夕": "ラナキュラ",
    "百瀬あぐり": "ラナキュラ",
    "藍川さな": "ラナキュラ",
    "黒木いろ": "ラナキュラ",
    "あみ乃(三野あみ乃)": "ラナキュラ",
    "姫乃るか": "myojou",
    "真希しの": "myojou",
    "澪奈ゆん": "myojou",
    "夏木まいか": "玉響storage",
    "天音ゆき": "玉響storage",
    "深音れい": "玉響storage",
    "月読えめ": "玉響storage",
    "藍澤ゆあ": "玉響storage",
    "三ツ矢真歩": "アイドルカレッジ",
    "今野穂乃花": "アイドルカレッジ",
    "伊藤歌音": "アイドルカレッジ",
    "峯島叶夢": "アイドルカレッジ",
    "島田詩音": "アイドルカレッジ",
    "志賀乃愛": "アイドルカレッジ",
    "熊里あかり": "アイドルカレッジ",
    "石塚汐花": "アイドルカレッジ",
    "若林春来": "アイドルカレッジ",
    "藤代梨々花": "アイドルカレッジ",
    "高橋舞夏": "アイドルカレッジ",
    "菜乙": "おむすびコロコロ",
    "徳富りん": "Gran☆Ciel",
    "氷ノ黎": "Gran☆Ciel",
    "源かんな": "Gran☆Ciel",
    "悠月れいあ": "ワンダーウィード 天",
    "東雲しおり": "ワンダーウィード 天",
    "山根優佳": "天空のシラバス",
    "貴野萌": "天空のシラバス",
    "園宮るか": "シークレットシャノワール",
    "日野美羽": "ケセラブルー",
    "木乃伊みさと": "ゑんら",
    "滝口きらら": "ゑんら",
    "哀原なな": "I to U $CREAMing!!",
    "有未りん": "I to U $CREAMing!!",
    "ましましゅろん": "STARNOTE",
    "播磨かな": "STARNOTE",
    "星乃あくあ": "STARNOTE",
    "結愛ゆあ": "STARNOTE",
    "花瀬みる": "STARNOTE",
    "七瀬マナ": "クマリデパート",
    "桃々シオン": "クマリデパート",
    "楓フウカ": "クマリデパート",
    "葵ミヅキ": "クマリデパート",
    "鈴音リン": "クマリデパート",
    "千浜もあな": "SCRAMBLE SMILE",
    "あいな(脳内パステル)": "脳内パステル",
    "あいり(AI♡RARA／脳内パステル)": "脳内パステル",
    "ことこ(脳内パステル)": "脳内パステル",
    "なの(脳内パステル)": "脳内パステル",
    "らら(AI♡RARA／脳内パステル)": "脳内パステル",
    "りる(脳内パステル)": "脳内パステル",
    "つき(ちょこみんと)": "ちょこみんと",
    "まほ(ちょこみんと)": "ちょこみんと",
    "みりな(ちょこみんと)": "ちょこみんと",
    "ゆき(ちょこみんと)": "ちょこみんと",
    "りぼん(ちょこみんと)": "ちょこみんと",
    "ちょこみんと(mint練習生)": "ちょこみんと",
    "あんり (キューハチパーセント！)": "キューハチパーセント！",
    "みのり（unSea）": "unSea",
    "まあちゃん8歳+虹花まる(ハイシーユース)": "ハイシーユース",
    "夜那香月": "GΛLNØA",
    "冬野ななせ": "ジエメイ",
    "天使茉莉": "MofruRock",
    "奈波芽生": "HoLo!HaLo!",
    "小川のの": "ROY Limited GIRLFRIEND",
    "来栖れんり": "ATLEPY",
    "口石めぐみ": "マリーメトロノーム*",
    "八雲りく": "ももいろプロジェクト",
    "葵ふう": "アキシブproject",
    "つぶつぶ★DOLL バンドスタイル「spinel」": "つぶつぶ★DOLL",
    "Not Found": "EBiDAN NEXT",
    "by standard": "EBiDAN NEXT",
})
# 2026-12-30 라운드12 스캔 — 별칭 high 50건(43그룹) → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · 표기 괄호 = 구명/약칭/설명(18) · 공식 X 대조 표기 변형(13) · 유닛·편성·선발·약칭(9) · 멤버명(괄호 그룹명)(10).
#  · canon 신규 프로필 2건: チアフル☆メルティー · ミームトーキョー(meme tokyo.) — 같은 라운드 신규 프로필(환경 ③) 선행 등록.
TEAM_ALIASES.update({
    "Morpho(Hi-Fi GIRLs PROJECT osaka)": "Morpho",
    "Poifull(Hi-Fi GIRLs PROJECT osaka)": "Poifull",
    "初瀬心晴(チアフル☆メルティー)": "チアフル☆メルティー",
    "MINORI(ミームトーキョー)": "ミームトーキョー(meme tokyo.)",
    "にぃよん！(NI＝YON)": "にぃよん！",
    "caprice(カプリス)": "caprice",
    "CAL&RES(天使にはなれない)": "CAL&RES",
    "Lumi Cherie(Luna Amour)": "Lumi Cherie",
    "ATARAYO (ex.ヲドルマヨナカ)": "ATARAYO",
    "Charlotte(関西アイドル)": "Charlotte",
    "SORRY.IDOL(すみません。)": "SORRY.IDOL",
    "にっぽんワチャチャ(にっぽんのウイルス)": "にっぽんワチャチャ",
    "もふる×クロス(ORE-YOME)": "もふる×クロス",
    "シュピネス(Shupines)": "シュピネス",
    "ハイシーユース(ハイシー練習生)": "ハイシーユース",
    "ラプラス(つばプリ)": "ラプラス",
    "MANATY(御伽マナ)": "MANATY",
    "とわる(アイドル)": "とわる",
    "UNION×CARAT": "UNIONxCARAT",
    "√REAL ｰルートリアルｰ": "√REAL -ルートリアル-",
    "Honey DeviI": "Honey Devil",
    "笑う門には福来る": "笑う門には福来たる",
    "bo∞km@rk": "b∞km@rk",
    "アイデライト": "アイディライト",
    "Orphlia": "Orphelia",
    "EVERYTHNG IS WONDER": "EVERYTHING IS WONDER",
    "Starlight Garden -ほしにわ-": "Starlight Garden",
    "DatuRA": "DaTuRa-ダチュラ-",
    "漆黒ノ協奏曲〜コンチェルト〜": "漆黒ノ協奏曲",
    "Tool to トゥール・トゥ": "Tool to",
    "GALNØA ｰガルノアｰ": "GΛLNØA",
    "新章 大阪☆春夏秋冬 with SYUKASYUN BAND": "新章 大阪☆春夏秋冬",
    "RAY BAND SET": "RAY",
    "RAY GROOVE SET": "RAY",
    "大阪24区ガールズ～お正月編成～": "大阪24区ガールズ",
    "道⽞坂69 姫初め選抜": "道玄坂69",
    "アイドルカレッジフレッシュ選抜": "アイドルカレッジ",
    "やっぱりまかろん。": "大集合やっぱりまかろん。",
    "chocolat lumière": "chocolat lumière（明治大学）",
    "BLUE PRINCIPAL": "BLUE PRINCIPAL 8期生",
    "かえかな(スプラウト学園)": "スプラウト学園",
    "さらん+しほ(スプラウト学園)": "スプラウト学園",
    "しほ+さらん(スプラウト学園)": "スプラウト学園",
    "なぎさ(スプラウト学園)": "スプラウト学園",
    "はななん(スプラウト学園)": "スプラウト学園",
    "ゆのん(スプラウト学園)": "スプラウト学園",
    "ゆめ(スプラウト学園)": "スプラウト学園",
    "みすず(ぴゅあふるすくりーむ)": "ぴゅあふるすくりーむ",
    "天乃えりん(first crush)": "first crush",
    "服部真希(くぴぽ)": "くぴぽ",
})
# 2026-12-30 라운드13 스캔 — 별칭 high 19건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · 커버리지 기여 12: 표기 변형 4(ミリオン！～Million Heaven Tokyo～ · uijn · SPRISE-スプライズ- · 寿々木はるか(ゆうみ陽)) ·
#    멤버명(그룹명) 8(天ヶ瀬なつ · 水浦愛心 · 本田ほのか(深月フユ) → Mi'Line Hearts 3 · 佐野るか · 宮川ももな · 成沢くれは · 天城芹華 → ai*ai 4 ·
#    のえ+りせら+なな(放課後アイドルらぼらとりー) 1).
#  · 寿々木はるか(ゆうみ陽) → 寿々木はるか 는 같은 라운드 신규 프로필(③) 선행 등록 후 연결.
#  · 정리용 7(커버리지 기여 0, canon 프로필 아직 없음): Alice girl'sＦ4 4 · おやまLove it♡ 3 — 정의만 예약(재등장·프로필 추가 시 자동 연결).
TEAM_ALIASES.update({
    "ミリオン！～Million Heaven Tokyo～": "MILLION HEAVEN TOKYO",
    "uijn": "uijin",
    "天ヶ瀬なつ": "Mi'Line Hearts",
    "水浦愛心": "Mi'Line Hearts",
    "本田ほのか(深月フユ)": "Mi'Line Hearts",
    "佐野るか": "ai*ai",
    "宮川ももな": "ai*ai",
    "成沢くれは": "ai*ai",
    "天城芹華": "ai*ai",
    "のえ+りせら+なな(放課後アイドルらぼらとりー)": "放課後アイドルらぼらとりー",
    "SPRISE-スプライズ-": "SPRISE",
    "寿々木はるか(ゆうみ陽)": "寿々木はるか",
    "七星あいん(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "桃羽すず(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "空条あかり(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "紫音 りせ(Alice girl'sＦ4)": "Alice girl'sＦ4",
    "Nana(おやまLove it♡)": "おやまLove it♡",
    "Rintan(おやまLove it♡)": "おやまLove it♡",
    "こっちゃん&あーちゃん(おやまLove it♡)": "おやまLove it♡",
})
# 2026-12-30 라운드14 스캔 — 별칭 high 32건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · ONE LOVE ONE HEART 멤버 로마자 1:1 대응 9(相原一心·久昌歩夢·洸瑛·笹原遼雅·飯塚瑠乃·イーチ·佐々木杏莉·藤咲碧羽·矢嶋由菜).
#  · 絶望キネマ 멤버 5(悼ミ弔·今世イ憂³·コ鳴しぐれ·蔡厄ノ髑·夢喰イ獏) · 瞬きのネビュラ 2(野村朱里·五十嵐かいと — 프로필 members 에 五十嵐かいと 추가).
#  · 舞台上のナノメートル 멤버 6(あかしふうか·藤咲なのは·小鳥遊恋·小鳥遊彩乃·樋口沙也夏·大川里菜 → 같은 라운드 신규 프로필 ③ 선행 등록 후 연결).
#  · 단건 8: 月依なのは→ニコニコ♡PRINCESS · 風音七彩→あいどっぐる · 宮原颯希→DIALOGUE＋ · 永井絵梨沙→永井絵梨沙(Rhyz Beat) ·
#            下園れいか→DaTuRa-ダチュラ- · Mikoto(アイドル)→Mikoto · #ワールドカオス→青春リセット · 大森靖子→ZOCX.
#  · 정리용 2(커버리지 기여 0 · canon 프로필 아직 없음): 午前0時のWARUAGAKI (木嶋仁美)→木嶋仁美/午前0時のWARUAGAKI(같은 프로젝트 기존 artist 행 ·
#    이 아이돌 행 자체도 ROUND14_ARTIST_DUP_ALIAS 로 artist 정리) · ひめ(めり〜めろん)→めり〜めろん(모체는 로리타 메이드카페 · 데이터셋에 없음).
TEAM_ALIASES.update({
    "相原一心": "ONE LOVE ONE HEART",
    "久昌歩夢": "ONE LOVE ONE HEART",
    "洸瑛": "ONE LOVE ONE HEART",
    "笹原遼雅": "ONE LOVE ONE HEART",
    "飯塚瑠乃": "ONE LOVE ONE HEART",
    "イーチ": "ONE LOVE ONE HEART",
    "佐々木杏莉": "ONE LOVE ONE HEART",
    "藤咲碧羽": "ONE LOVE ONE HEART",
    "矢嶋由菜": "ONE LOVE ONE HEART",
    "悼ミ弔": "絶望キネマ",
    "今世イ憂³": "絶望キネマ",
    "コ鳴しぐれ": "絶望キネマ",
    "蔡厄ノ髑": "絶望キネマ",
    "夢喰イ獏": "絶望キネマ",
    "野村朱里": "瞬きのネビュラ",
    "五十嵐かいと": "瞬きのネビュラ",
    "あかしふうか": "舞台上のナノメートルᝰ✍︎꙳⋆",
    "藤咲なのは": "舞台上のナノメートルᝰ✍︎꙳⋆",
    "小鳥遊恋": "舞台上のナノメートルᝰ✍︎꙳⋆",
    "小鳥遊彩乃": "舞台上のナノメートルᝰ✍︎꙳⋆",
    "樋口沙也夏": "舞台上のナノメートルᝰ✍︎꙳⋆",
    "大川里菜": "舞台上のナノメートルᝰ✍︎꙳⋆",
    "月依なのは": "ニコニコ♡PRINCESS",
    "風音七彩": "あいどっぐる",
    "宮原颯希": "DIALOGUE＋",
    "永井絵梨沙": "永井絵梨沙(Rhyz Beat)",
    "下園れいか": "DaTuRa-ダチュラ-",
    "Mikoto(アイドル)": "Mikoto",
    "#ワールドカオス": "青春リセット",
    "午前0時のWARUAGAKI (木嶋仁美)": "木嶋仁美/午前0時のWARUAGAKI",
    "ひめ(めり〜めろん)": "めり〜めろん",
    "大森靖子": "ZOCX",
})
# 2026-12-30 라운드17 스캔 — 별칭 high 4건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · NOVEL → NØVEL: 공식 X @novel__info · jpop-idol slug 'novel'(novel-185d4b3e) — Ø→O 표기 변형.
#  · ぴゅあふるすくりーむ(ノースサウンド新グループ候補生) → ぴゅあふるすくりーむ: idolgenba g-613e28b0bd(멤버 8명 일치·X Clf_Trainee).
#  · メンバー募集卍(バカは死ぬまでなおらない。) → バカは死ぬまでなおらない。: idolgenba g-357e241a29 · jpop-idol 공식 X bakashinu_.
#  · SYUKASYUN BAND → 新章 大阪☆春夏秋冬: TIGET 536044 밴드 세트 명의(기존 with SYUKASYUN BAND·(BAND SET) 별칭과 동일 규칙).
TEAM_ALIASES.update({
    "NOVEL": "NØVEL",
    "ぴゅあふるすくりーむ(ノースサウンド新グループ候補生)": "ぴゅあふるすくりーむ",
    "メンバー募集卍(バカは死ぬまでなおらない。)": "バカは死ぬまでなおらない。",
    "SYUKASYUN BAND": "新章 大阪☆春夏秋冬",
})
# 2026-12-30 라운드18 스캔 — 별칭 high 17건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · Aurora 멤버 6(天海りん·小夏ゆめ·小宵ほたる·想音みや(想﨑みや)·愛月ぱう·柑凪ゆうり) — 2027-01-09 오카시리조트×Aurora 라인업 동시 표기 · idolwatch group/1705 ·
#    공식 개인 X(Aurora_Rin__/Yume__/Hotaru__/Miya__/Paw__/Yuri__) oembed 200.
#  · wonder channel 멤버 3(桜木唯衣·佐々木りな·天瀬ひまり) — 2026-12-31 연말 오프회 라인업 동시 표기 · 프로필 members/memberProfiles 일치.
#  · 寿春歌 → マリーメトロノーム* — 2026-12-31 GiRLS POWER COUNTDOWN 라인업 동시 표기 · memberProfiles X(@8ktbk_hrk10) 일치.
#  · QUIN ARIA 멤버 2(上花楓裏·松岡ななせ) — Debut Live Prelude 라인업이 두 멤버 개인명 · 프로필 members 5인에 포함.
#  · さとりモンスター 멤버 2(森崎璃音·羽衣のん) — 공식 사이트(NTK Creation) 멤버 5인 명단 · 개인 X rio_satomon/non_satomon oembed 200.
#  · 柏木あずさ → ワンダーウィード 天 — 그룹 공식 X(@wonder__weed) 2026-12-17 멤버 발표(최연소·핑크·2/2).
#  · 日向あいる → MARUKADO — 공식 사이트 marukado.jp/profile-marukado · 개인 X 표시명 日向 あいる(MARUKADO).
#  · EBiDAN TOKYO → EBiDAN NEXT — Wikipedia EBiDAN NEXT(研究生 프로젝트 · 도쿄 명의 EBiDAN NEXT TOKYO) · 紅白/레코대상 표기.
#  · MILLION HEAVEN → MILLION HEAVEN TOKYO — 2027-01-04 新春！Girls on the cute(Zirco Tokyo) TicketDive 라인업은 MILLION HEAVEN TOKYO · 같은 그룹(공식 X @million__info).
#    자동싱크가 라인업 표기(MILLION HEAVEN)로 만든 blank 행을 기존 정본 프로필에 연결.
#  · B/Jewel·B/J𝐞w𝐞L → B/JeweL — DB 행 이름 B/Jewel(소문자 l) ↔ 공식 표기 B/J𝐞w𝐞L(B/JeweL · 공식 X @BJeweL_info) · 별칭 등록(정본 프로필 신설 row 는 B/JeweL).
#  · Ui(アイドル) → Ui · 蛍(アイドル) → 蛍 — 같은 2027-01-09 KAWAII PARTY CIRCUIT 라인업이 다른 소스에서 Ui·蛍 로 적힌 표기 변형(아이돌 구분용 괄호). 기존 Lily(アイドル)→Lily · Magi(アイドル)→Magi 와 같은 규칙.
#  · 石田みなみ(프로필 신설) — 원 STU48 1기 여배우. 공식 팬클럽 ishida-minami.jp(2026-12-22 TEAM-ODAC 제50회 공연 발표) · 소속 딥스킬 deep-skill.com/talent/005 · ja.wikipedia 石田みなみ(女優) · 공식 X @ishida_minami(oembed 200) · 5공연 출연.
TEAM_ALIASES.update({
    "天海りん": "Aurora",
    "小夏ゆめ": "Aurora",
    "小宵ほたる": "Aurora",
    "想音みや(想﨑みや)": "Aurora",
    "愛月ぱう": "Aurora",
    "柑凪ゆうり": "Aurora",
    "桜木唯衣": "wonder channel",
    "佐々木りな": "wonder channel",
    "天瀬ひまり": "wonder channel",
    "寿春歌": "マリーメトロノーム*",
    "上花楓裏": "QUIN ARIA",
    "松岡ななせ": "QUIN ARIA",
    "森崎璃音": "さとりモンスター",
    "羽衣のん": "さとりモンスター",
    "柏木あずさ": "ワンダーウィード 天",
    "日向あいる": "MARUKADO",
    "EBiDAN TOKYO": "EBiDAN NEXT",
    "MILLION HEAVEN": "MILLION HEAVEN TOKYO",
    "B/Jewel": "B/JeweL",
    "B/J𝐞w𝐞L": "B/JeweL",
    "Ui(アイドル)": "Ui",
    "蛍(アイドル)": "蛍",
})
# 2026-12-30 라운드19 스캔 — 별칭 high 8건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · おばち → Seirius — 『おばちフェス.LAB〜Vol.6〜』(2027-01-03 秋葉原COSMICLAB) 라인업에 おばち+Seirius 동시 표기 · 프로필 members 에 おばち · idolwatch おばち@Seirius.
#  · 蓼丸いちれん → 幽世脅嚇 — 『ZKS WORLD TOUR 2027 如月愛海生誕SP DAY2』(2027-01-10 渋谷 eggman) 라인업에 幽世脅嚇·蓼丸いちれん·白ロミ 동시 표기 · 프로필 members · idolwatch 蓼丸いちれん@幽世脅嚇(うそ吐生ナイショ 겸임).
#  · 末原千早里·井手璃夏 → MONODOLL — 『最乃怒雄流 決起集会 †S狂愛 123抗争†』(2027-01-23 大塚ハーツプラス) 라인업 동시 표기 · idolwatch group/172208(MONODOLL 2인).
#  · 齋藤有紗 → ラフ×ラフ — ja.wikipedia「齋藤有紗」= ラフ×ラフ リーダー · 프로필 members 「斎藤 有紗」의 旧字 齋 표기 · 개인 X @saito_arisa_ oembed 200.
#  · 橘彩音 → Onephony — 개인 이벤트 『橘彩音の『ぼっちじかん』』(2027-02-01 Zirco Tokyo) 단독 라인업 · 프로필 memberProfiles 橘彩音(xUrl one__ayane) · idolwatch 橘彩音@Onephony.
#  · 宇佐木にの → 夢みるアドレセンス — 프로필 memberProfiles 宇佐木にの(xUrl nino_yumeado) · idolwatch 宇佐木にの@夢みるアドレセンス(라운드18 medium → 멤버 DB 재확인).
#  · 陽向なつみ → ダイバーサバイバー — 프로필 memberProfiles 陽向なつみ(xUrl natsumi_divivor) · idolwatch 陽向なつみ@ダイバーサバイバー(라운드18 medium → 멤버 DB 재확인).
#  · MONODOLL members 末原千早里·井手璃夏 2명 보강(현재 비어 있음) · Re:CØRE members Neko·Rena·Ema·Yuna·Fuu 5명 보강(idolwatch group/185335).
TEAM_ALIASES.update({
    "おばち": "Seirius",
    "蓼丸いちれん": "幽世脅嚇",
    "末原千早里": "MONODOLL",
    "井手璃夏": "MONODOLL",
    "齋藤有紗": "ラフ×ラフ",
    "橘彩音": "Onephony",
    "宇佐木にの": "夢みるアドレセンス",
    "陽向なつみ": "ダイバーサバイバー",
})
# 2026-12-30 라운드20 스캔 — 별칭 high 3건 + 그룹 정본 별칭 1건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · -天架-tenka(-天- ten) → 天架 — 프로필 「天架」 bioJa 「-天架-は東京都を拠点に活動するアイドルグループ」 · 1/9 KAWAII PARTY CIRCUIT 라인업 표기 변형.
#  · クスノキロア(楠ろあ) → THE ORCHESTRA TOKYO — 『THE ORCHESTRA TOKYO年末特番『ゆくオケくるオケ 2026』』(2026-12-30 Veats Shibuya) 라인업 동시 표기 · 프로필 memberProfiles 楠ろあ(x @TOT_roa).
#  · 星宮ひかる(HIKARU(ex.QUEENS)) → マリークラウン — 元QUEENS HIKARU(7/1·大阪府) = マリークラウン 星宮ひかる(07/01·大阪府·X @MRCR_hikaru) · ありぃがとう2026(2026-12-30 WOMB LIVE).
#  · 天音啓 from とこらび → 永久のLovin'Struck（とこらび） — 공식 사이트 tocolovi.com MEMBER 天音 啓(그룹 정본 프로필 신설 · 라운드20 신규 프로필 high).
TEAM_ALIASES.update({
    "-天架-tenka(-天- ten)": "天架",
    "クスノキロア(楠ろあ)": "THE ORCHESTRA TOKYO",
    "星宮ひかる(HIKARU(ex.QUEENS))": "マリークラウン",
    "天音啓 from とこらび": "永久のLovin'Struck（とこらび）",
})
# 2026-12-30 라운드21 스캔 — 별칭 high 14건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · TOKYOPINK 2027代表会議(LOFT9 Shibuya 2027-01-12 · loft-prj.co.jp/schedule/loft9/371323 · zoc.life/live/31741) 공식 표기 「개인명(그룹명)」 8건:
#    荼緒あいみ→ZOCX · 紫凰ゆすら·宇城茉世→MAPA · 北川すず奈·近江環→THE PINK MINDS · 苺ﾕﾙ·杏守ｺｺｱ·透泡ｳﾀ→絶対少女(반각 가나 — NFKC 정규화로 프로필 members 와 일치).
#  · ENGimon 멤버 5(田中涼大·木村昂太·小林裕馬·林出有史·高橋翔吾) — ENGimon 공식 사이트 MEMBER 6명 · SURPASS 프로필 「◯◯（ENGimon）」 · ENGimon フリーイベント(2026-12-30 요도바시카메라 이케부쿠로).
#    ENGimon 프로필 빈 members 도 공식 6명(木村昂太·林出有史·濱崎勘良·小林裕馬·高橋翔吾·田中涼大)으로 보강.
#  · Catharsis → Catharsis〜カタルシス〜 — TIGET 551021 출연 표기 Catharsis · 공식 X @mens_idol0615 · 공식 사이트 catharsis-official.com.
TEAM_ALIASES.update({
    "荼緒あいみ": "ZOCX",
    "紫凰ゆすら": "MAPA",
    "宇城茉世": "MAPA",
    "北川すず奈": "THE PINK MINDS",
    "近江環": "THE PINK MINDS",
    "苺ﾕﾙ": "絶対少女",
    "杏守ｺｺｱ": "絶対少女",
    "透泡ｳﾀ": "絶対少女",
    "田中涼大": "ENGimon",
    "木村昂太": "ENGimon",
    "小林裕馬": "ENGimon",
    "林出有史": "ENGimon",
    "高橋翔吾": "ENGimon",
    "Catharsis": "Catharsis〜カタルシス〜",
})
# 2026-12-31 라운드22 스캔 — 별칭 high 3건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · 藤野セイラ → Jewel☆Garden-Sprout!! — 『Jewel☆Garden藤野バースデークラファン』(GOTANDA G7 2027-01-16 · ticketdive.com/event/seira_kurafan) · 공식 사이트 sprout.jewel-garden.jp/profile MEMBER 藤野セイラ(1/16 · 神奈川県) · 그룹 공식 X @_JewelGarden_.
#    보호 재확인: 공식 프로필에 생년·학년 없음 · 기존 memberProfiles 11명 공개 그대로 → 초등학생 이하 근거 없음(보호 플래그 무변경).
#  · III → Ill — 『Débutante vol.11』(品川ステラボール 2027-01-21) Eventernote 506347 「Ill(ex.twinpale)」 · LivePocket 표기 III · 프로필 Ill aliases Ill(ex.twinpale)·기존 alias 행 Ill(ex.twinpale)→Ill.
#  · 先生アイドルかなで → 放課後センセイ。 — 本人 X @senseidolkanade(oembed 200) 「33歳公務員の先生を辞めアイドルに挑戦中…」 · 東洋経済オンライン 2026-12-30 「「放課後センセイ。」のリーダーかなで(33)」 · 라이브포켓 笑顔¥0(2027-01-20)·Challenge Fes vol.4(2027-01-29) 출연 표기.
TEAM_ALIASES.update({
    "藤野セイラ": "Jewel☆Garden-Sprout!!",
    "III": "Ill",
    "先生アイドルかなで": "放課後センセイ。",
})
# 2026-12-31 라운드23 스캔 — 별칭 high 8건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · 九條·塩崎·ハルト·叶·いつき → イリーガルポップ — anarchy inc. 공식 아티스트 페이지 MEMBER 6명 · LivePocket 『INiTiATiON 特別版 -塩崎生誕祭-』(初台DOORS 2027-01-06 · livepocket.jp/e/arczf) 출연 표기(イリーガルポップ / 九條 / 塩崎 / ハルト / 叶 / いつき). 프로필 빈 members 5명 보강.
#  · 涼凪ゆゆ → キミと青春をもっと — idolgenba 멤버 페이지(メンバーカラー 青 · 2027-01-16 卒業予定) · X @kimiao_yuyu(oembed 200) · 2027-01-16 池袋Only You 『キミと青春をもっと 涼凪ゆゆ卒業公演』. 프로필 members 5→6명·memberProfiles 추가.
#  · 燈舞りん·鈴鳴すばる → まりなす — VEXZ 공식 vexz.co.jp 「燈舞りんと天才猫型帰国子女の鈴鳴すばるの二人組！」 · 燈舞りん TOMA RIN(2002-07-31) · 鈴鳴すばる SUZUNA SUBARU(2002-09-17) · X @tomarindesu(oembed 200). 프로필 빈 members 2명 보강 + bio 4인조→2인조 정정.
#  보호 재확인: 8건 모두 성인/버추얼 공식 생년 공개 · 초등학생 이하 근거 없음 → 보호 플래그 무변경.
TEAM_ALIASES.update({
    "九條": "イリーガルポップ",
    "塩崎": "イリーガルポップ",
    "ハルト": "イリーガルポップ",
    "叶": "イリーガルポップ",
    "いつき": "イリーガルポップ",
    "涼凪ゆゆ": "キミと青春をもっと",
    "燈舞りん": "まりなす",
    "鈴鳴すばる": "まりなす",
})
# 2026-12-31 라운드24 스캔 — 별칭 high 8건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · 大空紅鈴 · 一之瀬あむ · 結城愛美莉 → DA・BAMBI — 프로필 members 포함 · アビライズ新年パーティー2027(五反田Gスクエア 2027-01-03) 라인업 멤버 개인명+그룹명 병기.
#  · 髙橋恋 · 朝里悠姫 → ツボミシンフォニー — 프로필 members 포함(朝里悠姫는 Cronne* 멤버 · 크로코다일 성우 프로필 · tsubomi-symphony.com · X @asari_yuuhi) · TSUBOMI Symphony 라인업.
#  · 月見夜零 → 漆黒ノ協奏曲 — X @rei_concerto 「漆黒ノ協奏曲 ホワイト担当」 · TIGET 549877 『漆黒ノ協奏曲月見夜零生誕祭』 · ゲンバイキタイ(現役 3인: オトギノマオイ·月見夜零·真白ユキミ).
#  · 絵恋ちゃんと楽器 → 絵恋ちゃん — ja.wikipedia 「絵恋ちゃん」別名義 絵恋ちゃんと楽器(バンド編成時).
#  · 出演：LILY&YU → LILY&YU — 라인업 표기 「出演：LILY&YU」 접두 「出演：」 가 붙은 같은 팀(프로필 LILY&YU 존재).
#  보호 재확인: 8건 모두 성인/공식 생년 공개 · 초등학생 이하 근거 없음 → 보호 플래그 무변경.
TEAM_ALIASES.update({
    "大空紅鈴": "DA・BAMBI",
    "一之瀬あむ": "DA・BAMBI",
    "結城愛美莉": "DA・BAMBI",
    "髙橋恋": "ツボミシンフォニー",
    "朝里悠姫": "ツボミシンフォニー",
    "月見夜零": "漆黒ノ協奏曲",
    "絵恋ちゃんと楽器": "絵恋ちゃん",
    "出演：LILY&YU": "LILY&YU",
})
# 2026-12-31 라운드25 스캔 — 별칭 high 3건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · め！ → めっ！ — 心斎橋SUNHALL 2027-01-19「MAD'S iNK presents『狂い倒れ-無料版-』」공식 출연진 めっ！ · TicketDive 표기 め！ · idolwatch めっ！(@me_info_) 1/19 일정 등재.
#  · TEARS → TEARS-ティアーズ- — idolgenba 2027-01-11「IDOL PORT mini Vol.16」(Zirco Tokyo) 26번 출연 TEARS-ティアーズ- · TicketDive/LivePocket 표기 TEARS · 정본 프로필 members 6인.
#  · 鎮卓半 → 不思議BOYS — X @chin_taku 「不思議BOYS リーダー兼プロデューサー」 · 2026-12-31 新宿SAMURAI 大忘年会 타임테이블 「歌司会：鎮卓半」 · プロ필 members 빈칸 → 鎮卓半 보강.
#  보호 재확인: 3건 모두 성인/공식 생년 공개 · 초등학생 이하 근거 없음 → 보호 플래그 무변경.
TEAM_ALIASES.update({
    "め！": "めっ！",
    "TEARS": "TEARS-ティアーズ-",
    "鎮卓半": "不思議BOYS",
})
# 2026-12-31 라운드26 스캔 — 별칭 high 3건 + 신규 프로필 행 표기 2건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · 桜羽ねね(桜羽寧々) → myojou — X @myojou_nene 「myojou（@info_myojou）新メンバー 2026.10.25~」 · myojou 공식 X 2026-10-19 신멤버 발표(NAME 桜羽 ねね · BIRTHDAY 08.30 · COLOR 緑 · FROM 千葉県) · 2026-12-31 myojou oneman live "冬星" 라인업. 표기 변형 桜羽ねね·桜羽寧々 도 같은 정본으로.
#  · 齋藤ザーラチャヒヨニ → fishbowl — fishbowl 공식 프로필(fishbowl.jp/profile) 2004/5/12생 静岡県沼津市·グリーン担当 · スポニチ 2024-01-25 신멤버 加入 · 2027-02-12「Night TUNES SP OSAKA」(心斎橋BIGCAT) 라인업.
#  · 愛野さくら → ゆあどーる — SHOWROOM 프로필「愛野さくら【ゆあどーる】」(room 556256) · jpop-idol.live ゆあどーる 멤버 목록 · 2027-01-17 成宮ねむ生誕祭(五反田Gスクエア) 라인업.
#  · 姫矢ゆず(河合柚花/姫上ゆず) → 姫矢ゆず — 라운드26 신규 프로필(솔로 아이돌 · X @yuzu_himechann) 로 흡수. 별칭 행 표기 그대로 매핑 + 河合柚花·姫上ゆず 도 같은 정본으로.
#  · 千慄リベリオ → 千慄レベリオ — 라운드26 신규 프로필(6인조 · BUZZ PROJECT · X @revelio_0303). 공식 표기 千慄レベリオ, 이벤트 표기 千慄リベリオ 는 오기 → 매핑.
#  보호 재확인: 5건 모두 연령 미공개 또는 성인 · 초등학생 이하 근거 없음 → 보호 플래그 무변경.
TEAM_ALIASES.update({
    "桜羽ねね(桜羽寧々)": "myojou",
    "桜羽ねね": "myojou",
    "桜羽寧々": "myojou",
    "齋藤ザーラチャヒヨニ": "fishbowl",
    "愛野さくら": "ゆあどーる",
    "姫矢ゆず(河合柚花/姫上ゆず)": "姫矢ゆず",
    "河合柚花": "姫矢ゆず",
    "姫上ゆず": "姫矢ゆず",
    "千慄リベリオ": "千慄レベリオ",
})
# 2026-12-31 라운드27 스캔 — 별칭 high 4건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · MIRROR → Mirror,Mirror — 2027-02-12 ちゅらまちゅりサーキット 공식 라인업 4곳(KAMAITACI 공식 사이트·TicketDive·idolgenba 63조·IDOL Watch 115조) 모두 'Mirror,Mirror' 표기 · eventernote 만 'MIRROR(みらー)' 축약 표기.
#  · センゼロランカー → ゼンゼロランカー — 2027-01-03 めゆちゃん救魔大作戦♥(新宿club SCIENCE) idolgenba·TuneCore Japan·OshiDoki·アイドルナビ 모두 'ゼンゼロランカー' · eventernote 만 'センゼロランカー' 오기.
#  · ぼや〜じゅ → ぼや〜ぢゅ — 2027-01-07 アイドル好きで何がわるい(アメリカ村FANJ twice) idolgenba 'ぼや〜ぢゅ' · eventernote 만 'ぼや〜じゅ' 표기 흔들림.
#  · Lumi Proma → Lumi Prima — 2027-01-09 SCLIVE(アメリカ村 DROP) EVEMO·IDOL Watch 스케줄 'Lumi Prima' · TicketDive·idolgenba 라인업 'Lumi Proma' 오기.
#  보호 재확인: 4건 모두 기존 정본 프로필(성인 또는 연령 미공개) 별칭 행 → 보호 플래그 무변경.
TEAM_ALIASES.update({
    "MIRROR": "Mirror,Mirror",
    "センゼロランカー": "ゼンゼロランカー",
    "ぼや〜じゅ": "ぼや〜ぢゅ",
    "Lumi Proma": "Lumi Prima",
})
# 2026-12-31 라운드28 스캔 — 별칭 high 3건 → 정본 별칭(수동 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · Re:ARIA → Red Radiance — PR TIMES 2026-12-21(グッドチョイスエンタテインメント) '圧倒的な歌唱力と表現力を武器に、Red Radianceからさらなる進化を遂げる「Re:ARIA」' · 音楽ナタリー·ガルポ! 동일 ·
#    2027-01-17 グッドチョイス祭り 라인업 Re:ARIA(Red Radiance 없음) · TicketDive 아티스트 dIC1B6J3b8Lxe7IbFaCt · 2027-01-26 KAWAII PARTY CIRCUIT DX · 2/23 TOKYO GIRLS GIRLS extra!! 출연.
#  · カンロチ → カンロヂ//COOL — idolgenba カンロチ(g-9fb2fa9887) 沿革·参照元(narrow.jp/production/4384)이 カンロヂ//COOL(g-e4472f0130)과 동일 · 출연 6건 전부 같은 이벤트(共演 7회) · 공식 X @kankaku_logic 에 カンロチ 단독 표기 없음 → 오타·중복 표기.
#  · めぐりん from 立ドル （立教大学） → 立教アイドル研究会 — 공식 X @rikkyoidol 2026-12-01 'ゆなめぐひめりんfrom立ドル として出演' · 2027-01-24 UNISTAGE(アキバステラキューブ) 라인업 · 모체 정본 프로필 立教アイドル研究会.
#  보호 재확인: 3건 모두 기존 정본 프로필(성인 또는 연령 미공개) 별칭 행 → 보호 플래그 무변경.
TEAM_ALIASES.update({
    "Re:ARIA": "Red Radiance",
    "カンロチ": "カンロヂ//COOL",
    "めぐりん from 立ドル （立教大学）": "立教アイドル研究会",
})
# 2027-01-01 오사카 빈 프로필 50팀 보강 — 별칭 8건(공식 사이트·정본 프로필 대조 확인).
#  · RiiNA → 彩月莉愛: 공식 사이트 https://satsuki-riina.com/ 'ポップな「彩月莉愛」とロックな「RiiNA」の２つの名義を使い分け' · X @stk_riina.
#  · 飴色りんご·紫藤らら·陽咲みお·明鏡みらの·世野つばさ·茉野ゆに·白神れべる → chuLa: chuLa 공식 사이트 https://scot-inc.jp/chula/ 현 멤버 7명 표기·
#    정본 프로필 memberProfiles 7명 등재 · 2027-02-23 ちゅらとトキメキ♡お届けツアー OSAKA(バナナホール) 라인업이 chuLa 와 멤버 7명을 함께 전개.
TEAM_ALIASES.update({
    "RiiNA": "彩月莉愛",
    "飴色りんご": "chuLa",
    "紫藤らら": "chuLa",
    "陽咲みお": "chuLa",
    "明鏡みらの": "chuLa",
    "世野つばさ": "chuLa",
    "茉野ゆに": "chuLa",
    "白神れべる": "chuLa",
})
# 2027-01-01 오사카 잔여 8팀 마무리 — 별칭 1건: 矢井田美晴(구 한자 표기) → alpha⁂Lux.
#  · X @AX_miharu 프로필 200(1,756) '矢井田みはる🐷alpha⁂Lux' '@alphalux_infoの新メンバー🐷' ·
#    2026-09-08 https://x.com/AX_miharu/status/2097319304601735631 'alpha⁂Luxのメンバーになりました！矢井田みはるです🐷…' ·
#    2026-12-27 https://x.com/AX_miharu/status/2137162396162773103 '推し事.Live年末祭🐙とCUTiE TiME２現場…' · idolwatch https://idolwatch.jp/group/53066 멤버 矢井田みはる ·
#    2027-01-11 DREAMIDOL in梅田BANGBOO(eventernote) 라인업의 '矢井田美晴' 표기 = 같은 사람(현 활동명 矢井田みはる).
#    정본 alpha⁂Lux 프로필 memberProfiles 에 이미 矢井田みはる(@AX_miharu)·aliases·evidence 동시 기재(미성년 신호 없음 · 새 사진·SNS 생성 0).
TEAM_ALIASES.update({
    "矢井田美晴": "alpha⁂Lux",
})
# 2027-01-01 도쿄 빈 팀 1차 배치 — 멤버명 별칭 27건 → 정본 프로필(공식 출연 목록·프로필 members 대조 · 정본 프로필 aliases 와 같은 값의 이중 안전장치).
#  · MixVeil 멤버 7: TicketDive https://ticketdive.com/event/mixview03 MixView vol.3 (2027-01-31 Spotify O-nest) 출연 MixVeil + 涼掛凛·佐野麗奈·三好麗奈·成瀬ほの·加藤玲菜·島津凛々華·香久耶ゆね = 프로필 members 7명 전원 일치.
#  · セツナソウ 멤버 5: TicketDive https://ticketdive.com/event/toa-0320 セツナフェス-渋谷とあ生誕祭- (2027-03-20 代々木ミューズホール) 출연 相楽栞里·渋谷とあ·音羽ひより·苑田笑奈·結季れおな = 프로필 members 일치.
#  · いぎなり東北産 멤버 8: Eventernote https://www.eventernote.com/events/506965 3rdシングル「ガチ健気」リリースイベント (2027-02-06) 출연 그룹 + 멤버 9명(기존 별칭 律月ひかる 포함) = 프로필 members 9명과 정확히 일치.
#  · ATLEPY 멤버 3: TIGET https://tiget.net/events/550441 【GGぱーちぃ～新年会特別編～】(2027-01-03) 참가 멤버 りり·ひとみ·ここ = 石山莉々奈·那月仁美·桜色ここ.
#  · Ma’Scar’Piece 멤버 2: Eventernote https://www.eventernote.com/events/494765 電音部 5th LIVE DAY2 (2027-02-21 TACHIKAWA STAGE GARDEN) 甘崎結依梨（明前 魅音役）· 咲間なぎ（松蔭 聖那役）· Ma’Scar’Piece from電音部.
#  · ジエメイ 1(黎鮫ワナ): idolgenba https://idolgenba.com/events/901cd7d3-8f63-4806-b0d1-7efc7e582300 アイドル歌会2027 新春スペシャル (2027-01-14 表参道GROUND) 출연 + 프로필 members 일치.
#  · アイオケ 1(根本流風): Eventernote https://www.eventernote.com/events/499099 舞台『ガールズバンドクライ』 캐스트 표기 '安和すばる役：根本流風（アイオケ）' + 프로필 members 일치.
TEAM_ALIASES.update({
    "香久耶ゆね": "MixVeil",
    "成瀬ほの": "MixVeil",
    "島津凛々華": "MixVeil",
    "佐野麗奈": "MixVeil",
    "加藤玲菜": "MixVeil",
    "三好麗奈": "MixVeil",
    "涼掛凛": "MixVeil",
    "相楽栞里": "セツナソウ",
    "苑田笑奈": "セツナソウ",
    "結季れおな": "セツナソウ",
    "音羽ひより": "セツナソウ",
    "渋谷とあ": "セツナソウ",
    "橘花怜": "いぎなり東北産",
    "葉月結菜": "いぎなり東北産",
    "伊達花彩": "いぎなり東北産",
    "北美梨寧": "いぎなり東北産",
    "藤谷美海": "いぎなり東北産",
    "桜ひなの": "いぎなり東北産",
    "吉瀬真珠": "いぎなり東北産",
    "安杜羽加": "いぎなり東北産",
    "石山莉々奈": "ATLEPY",
    "那月仁美": "ATLEPY",
    "桜色ここ": "ATLEPY",
    "甘崎結依梨": "Ma’Scar’Piece",
    "咲間なぎ": "Ma’Scar’Piece",
    "黎鮫ワナ": "ジエメイ",
    "根本流風": "アイオケ",
})
# 2027-01-01 도쿄 빈 팀 2차 배치 — 별칭 2건(공개 공식 출연 페이지 표기·정본 프로필 대조 확인).
#  · ヒトノユメ-Hitonoyume- → ヒトノユメ: 공식 lit.link https://lit.link/en/hitonoyume0402 제목 'ヒトノユメ-Hitonoyume-' · 멤버 5명(空音ふさ·彗羅なごみ·立花みか·鈴宮みり·萌結こゆ) 일치 ·
#    2027-01-02 CHOTTO FES 新春 iDOL LIVE(渋谷ストリームホール) TIGET https://tiget.net/events/550327 라인업 표기 'ヒトノユメ'(idolgenba 표기 'ヒトノユメ-Hitonoyume-' 와 같은 공연) · 정본 프로필 members 일치.
#  · ダイバーサバイバー日向なつみ → ダイバーサバイバー: TIGET https://tiget.net/events/543365 IDOL Pl@net ちゃんねる NEO #99(2027-01-11 ワロップ放送局) 출연자 표기 '陽向なつみ（ダイバーサバイバー）' ·
#    정본 프로필 members('陽向なつみ')·memberProfiles(xUrl natsumi_divivor) 일치(2026-12-30 별칭 陽向なつみ → ダイバーサバイバー 의 라인업 표기 변형).
TEAM_ALIASES.update({
    "ヒトノユメ-Hitonoyume-": "ヒトノユメ",
    "ダイバーサバイバー日向なつみ": "ダイバーサバイバー",
})
# 2027-01-01 도쿄 빈 팀 3차 배치 — 별칭 32건(공개 공식 출연·프로필·공식 스토어 대조). 정본 프로필은 data/idol_team_profiles.json.
#  · BLUE PRINCIPAL（青山学院大学） ← さえ·すず·なーたん·のあん·はるる·ほのぴ·まぁぴ·もあち·ゆうこ·うい·くるたん·めぐ·もしも·るじゅ·つき·はなの·みかん·めろ·るる·ろん·みりにゃ: 공식 lit.link https://lit.link/en/blueprincipal '青山学院大学公認 アイドルコピーダンス愛好会 BLUE PRINCIPAL' · 공식 X @BluePri_AGU · LivePocket https://livepocket.jp/e/ieq0e 【BLUE PRINCIPAL 3rd単独公演"青いノスタルジア"】(2027-03-06 YOANI Live Station · 販売元 BLUE PRINCIPAL · 公式X @BluePri_AGU 안내) 出演者 21명(さえ·すず·なーたん·のあん·はるる·ほのぴ·まぁぴ·もあち·ゆうこ·うい·くるたん·めぐ·もしも·るじゅ·つき·はなの·みかん·めろ·るる·ろん·みりにゃ) = 이 21명 전원이 BLUE PRINCIPAL 명의 공연 출연자. 공식 스토어 BLUE PRINCIPAL.stores https://blueprincipal.stores.jp/items/6b2120592f78757fdd89e896 (参加メンバー 7期生：さえ、すず / 8期生：のあん / 9期生：くるたん、みりにゃ / 10期生：つき、はなの、みかん、めろ、ろん) · https://blueprincipal.stores.jp/items/6b25e72f0dc9325e7891d59b (7期生：さえ / 8期生：かこ、なーたん、はるる / 9期生：すずめ、めぐ、もしも、るじゅ / 10期生：つき、みかん、めろ、るる) 로 세대별 멤버명 일치. ※ 기존 'BLUE PRINCIPAL 8期生' 프로필은 UNISTAGE 8期生 유닛 명의(2027-01-09)라 별도 유지 — 이 프로필은 7~10期 전원이 나오는 서클 명의 BLUE PRINCIPAL.
#  · 狂愛 ← いと·ユニ·ルウ·アオト: LivePocket https://livepocket.jp/e/yd3e_ 「狂愛 〜1st one-man live〜」(2027-03-14 SHIBUYA DIVE · 販売元 株式会社KRFN) 出演者 いと·ユニ·ルウ·アオト 4명 · GIGGS https://giggs.eggs.mu/live/tokyo/shibuya/cm6z0bz9t001prfrchr6r93l1/bnt6n32iti 같은 공연 ARTIST いと/ユニ/ルウ/アオト · buppan https://buppan.app/events/kyoai-dive-2027-03-14 '狂愛 〜1st one-man live〜' 出演 4명
#  · アミューズLaLa♪ハッピーランド ← いとうあいか: 공식 통판 いとう屋さん「PIECE of HAPPINESS」 https://110aika110.thebase.in/ = 「いとうあいか」公式通販 · 동 숍 CD 크레딧 'ＣＤ制作プロデュース いとうあいか（アミューズLaLa♪ハッピーランド）' · TIGET https://tiget.net/events/539724 【1/10(日)】ワンマンライブ「110JACKPOT」アミューズLaLa♪ハッピーランド/いとうあいか (秋葉原 CLUB GOODMAN · 主催者 いとうあいかTIGET) · 정본 프로필 공식 X @110aika110 = '110(いとう)+aika' · 공식 숍이 アミューズLaLa♪ハッピーランド 앨범·원맨 티켓을 いとうあいか 명의로 판매
#  · ~ KNIGHT of ROUND'z ~ ← KNIGHT of ROUND: idolgenba https://idolgenba.com/events/af47ce72-b441-4067-98d3-765041dff108 あけおめっサンスvol.39 (2027-01-06 吉祥寺シータ) 라인업 'KNIGHT of ROUND' · 같은 공연(2027-01-06 Kichijoji Theta 'Akeome-ssance vol.39')을 LivePocket 아티스트 페이지 ~ KNIGHT of ROUND'z ~ 가 '~ KNIGHT of ROUND'z ~' 표기로 게재 · tunecore https://www.tunecore.co.jp/the-magazine/newreleases/626329 장르 'アイドル(男性)' — 같은 メンズアイドル 유닛의 표기 변형(기호·z 생략).
#  · READY KITTY ← READYKIITY: idolgenba https://idolgenba.com/events/af47ce72-b441-4067-98d3-765041dff108 あけおめっサンスvol.39 (2027-01-06 吉祥寺シータ) 라인업 'READYKIITY' · 같은 공연(2027-01-06 Kichijoji Theta 'Akeome-ssance vol.39') LivePocket 라인업 'READY KITTY' · REKISEN-歴戦- (2026-12-14 新宿ReNY https://ruido.org/reny/2026/12/dec/14.html) 표기 'READYKIITY' → 같은 유닛 띄어쓰기 변형.
#  · 和娘。《なごむすめ》（和洋女子大学） ← ハロプロ部from和娘。《なごむすめ》（和洋女子大学）: 공식 스토어 ABOUT https://nagomusume.stores.jp/about '和洋女子大学 アイドルコピーダンスサークル和娘。《なごむすめ》' · 공식 X @official_Nago · Eventernote https://www.eventernote.com/events/506779 UNISTAGE(2027-01-24 アキバステラキューブ) 공연문 【出演】◯コピーダンスチーム … ハロプロ部from和娘。《なごむすめ》（和洋女子大学） · 출연자란 '和娘。' — 모체 서클의 하로프로부 유닛.
#  · IDOLHOUSE ← 綾瀬さな: 공식 사이트 https://www.idolhouses.com/ Member '綾瀬 さな (Ayase Sana)' · 개인 lit.link https://lit.link/en/AyaseSana_IDOLHOUSE 'IDOLHOUSE2期生 ホワイト担当綾瀬さな' · SHOWROOM https://www.showroom-live.com/room/profile?room_id=484665 프로필 'X(Twitter) @T39hG4' · 공식 블로그 https://idolhouse.dreamlog.jp/archives/6801370.html '綾瀬さな … IDOLHOUSE現リーダー'
#  · 花と風 ← 晴翔: 공식 X @hanakaze_info https://x.com/hanakaze_info 아티스트 사진 게시(2026-07-16) 멤버 '💙晴翔 @fromhk_haruka' · buppan https://buppan.app/artists/花と風 (公式 X @hanakaze_info) · jpop-idol.live 멤버 목록 https://jpop-idol.live/membership-join/boy-idol-datebase/bnh/ '花と風 … 晴翔' · 공식 유튜브 花と風-光- (少年T 프로듀스 メンズアイドル)
#  · Def Class ← JJ(Def Class): 공식 https://defclass.bitfan.id/ PROFILE 'HIPHOPを操るダンスボーカルグループ Def Class' · 멤버 'JJ(ジェージェー)' (BIRTHPLACE PHILIPPINES · COLOR VIOLET · X @defclass_jj) · Eventernote https://www.eventernote.com/events/502324 (2027-01-25 豊洲PIT) 출연 'JJ(Def Class)'
TEAM_ALIASES.update({
    "さえ": "BLUE PRINCIPAL（青山学院大学）",
    "すず": "BLUE PRINCIPAL（青山学院大学）",
    "なーたん": "BLUE PRINCIPAL（青山学院大学）",
    "のあん": "BLUE PRINCIPAL（青山学院大学）",
    "はるる": "BLUE PRINCIPAL（青山学院大学）",
    "ほのぴ": "BLUE PRINCIPAL（青山学院大学）",
    "まぁぴ": "BLUE PRINCIPAL（青山学院大学）",
    "もあち": "BLUE PRINCIPAL（青山学院大学）",
    "ゆうこ": "BLUE PRINCIPAL（青山学院大学）",
    "うい": "BLUE PRINCIPAL（青山学院大学）",
    "くるたん": "BLUE PRINCIPAL（青山学院大学）",
    "めぐ": "BLUE PRINCIPAL（青山学院大学）",
    "もしも": "BLUE PRINCIPAL（青山学院大学）",
    "るじゅ": "BLUE PRINCIPAL（青山学院大学）",
    "つき": "BLUE PRINCIPAL（青山学院大学）",
    "はなの": "BLUE PRINCIPAL（青山学院大学）",
    "みかん": "BLUE PRINCIPAL（青山学院大学）",
    "めろ": "BLUE PRINCIPAL（青山学院大学）",
    "るる": "BLUE PRINCIPAL（青山学院大学）",
    "ろん": "BLUE PRINCIPAL（青山学院大学）",
    "みりにゃ": "BLUE PRINCIPAL（青山学院大学）",
    "いと": "狂愛",
    "ユニ": "狂愛",
    "ルウ": "狂愛",
    "アオト": "狂愛",
    "いとうあいか": "アミューズLaLa♪ハッピーランド",
    "KNIGHT of ROUND": "~ KNIGHT of ROUND'z ~",
    "READYKIITY": "READY KITTY",
    "ハロプロ部from和娘。《なごむすめ》（和洋女子大学）": "和娘。《なごむすめ》（和洋女子大学）",
    "綾瀬さな": "IDOLHOUSE",
    "晴翔": "花と風",
    "JJ(Def Class)": "Def Class",
})
# 2027-01-01 D-1~D-3 빈 시각 보강 + 도쿄 후속 정리 — 별칭 2건(かすみ草とステラ 2·3기생 단독공연).
#  · かすみ草とステラ２期生 · かすみ草とステラ３期生 → かすみ草とステラ: 정본 그룹의 기수별 단독공연 명의.
#    공식 SHIBUYA RING 페이지(2026-11-15 2期生単独公演「交換日記 ”同じページを、もう一度”」 · 2026-10-17 3期生単独公演「四つ葉の栞」-VOL.4)이
#    모두 ▼出演：かすみ草とステラ 로 표기 · 2027-01-17 두 공연 TicketDive https://ticketdive.com/event/Kastella_2nd_0117 · https://ticketdive.com/event/Kastella_3rd_0117
#    제목이 「かすみ草とステラ 2027!!! ２期生単独公演」·「かすみ草とステラ３期生単独公演〜市川こころプロデュース〜」, 문의처 かすみ草とステラ(kastella.info@gmail.com) → 같은 그룹 기수별 공연.
TEAM_ALIASES.update({
    "かすみ草とステラ２期生": "かすみ草とステラ",
    "かすみ草とステラ３期生": "かすみ草とステラ",
})
# 2027-01-02 새벽 빈 팀 배치 — 별칭 6건(공개 공식 출연·공식 프로필 대조). 정본 프로필은 data/idol_team_profiles.json.
#  · かすみ草とステラ ← かすみ草とステラ(4期生): 공식 X @Kastella_OFC 2026-12 「4期生単独公演開催決定「かすみ草とステラ 2027!!! 4期生単独公演」1月17日 SHIBUYA RING」 https://x.com/Kastella_OFC/status/2138628745741373594 · 2026-05-13 「かすみ草とステラ4期生 個人アー写公開！ 花井詩」 https://x.com/Kastella_OFC/status/2054553015374487571 · TicketDive https://ticketdive.com/event/Kastella_4th_0117 「かすみ草とステラ 2027!!! ４期生単独公演」(2027-01-17 SHIBUYA RING) 出演 かすみ草とステラ4期生 · TicketDive https://ticketdive.com/event/idol_infinity_premium_vol20 라인업 「かすみ草とステラ(4期生)」 · 기존 별칭 かすみ草とステラ２期生·３期生과 같은 기수별 단독공연 명의.
#  · らぶしっく ← えつや: 공식 X @Lovesick_info 프로필 멤버 '#さくら #うと #ゆそん #たいよう #えつや #りょう #さつき #たろ' · 공식 사이트 https://lovesick-official.com/profile/etsuya/ 「えつや 担当カラー 白 誕生日 3月2日」 (© RINDO Entertainment) · X @etsuya_lvsk 프로필 '白色 サブ@etsuyasabu' · LivePocket https://livepocket.jp/e/nextstage20270119 「NEXT STAGE Vol. 3」 (2027-01-19 WWW X · 販売元 RINDO Entertainment) 出演 えつや.
#  · ワンダーウィード天 ← 藤波ななみ(海堂七音): 공식 X @wonder__weed 新個人ビジュアル 「藤波ななみ メンバーカラー：パープル 誕生日：8/8 X：@nanami_fujinami」 https://x.com/wonder__weed/status/2133495829210280073 · X @nanami_fujinami 프로필 '藤波 ななみ【ワンダーウィード天】 @wonder__weed パープル担当' · X @nanane_kaido 「生誕祭&卒業ライブ…海堂七音でした」 (2026-08-15) — 海堂七音 → 藤波 ななみ 명의 변경 · 2027-01-09 上野恩賜公園野外ステージ「rock field ULTRA LIVE in 上野」 라인업 藤波ななみ(海堂七音).
#  · SUPER☆GiRLS ← 門林有羽: SUPER☆GiRLS 공식 사이트 PROFILE https://supergirls.jp/profile/detail.php?id=1001910 「門林有羽 (かどばやしゆう) 生年月日 1998年10月28日 出身地 大阪府 · 超絶カラー アクア・ブルー」 · X @SG4_YUU 프로필 '門林 有羽(スパガ) スパガ(@SUPERGiRLS_AMG)水色 大阪府出身' · ja.wikipedia 門林有羽 · 2027-01-12 パームス秋葉原店『楽遊アイドルフェス～新年SP～』 라인업 門林有羽.
#  · けっぱって東北 ← 福島ゆか: 공식 X @wearefromTohoku 프로필 '#けっぱって東北 #福島ゆか@veryuka(福島)#小日向あおい@aoikopinata(宮城)#志田結華@shidadabe(岩手)#山本奏羽@kanau__yamamoto(山形)' · X @veryuka 「福島ゆか けっぱって東北 … 福島県出身 … けっぱって東北の赤べこレッド」 · 공식 사이트 https://www.kpt-tohoku.com/ 「けっぱって東北 4名」 · 2027-01-12 パームス秋葉原店『楽遊アイドルフェス～新年SP～』 라인업 福島ゆか·けっぱって東北.
#  · iCO ← 吉國唯: 공식 X @icoico_official 프로필 'iCO(イコ) member:吉國 唯(@yoshikas000) ヒロチカ(@AaaHirochika)' https://x.com/icoico_official · ja.wikipedia「iCO (音楽ユニット)」'吉國唯（ボーカル・ギター）とヒロチカ（ドラム）による音楽ユニット' https://ja.wikipedia.org/wiki/ICO_(音楽ユニット) · 공식 팬클럽 PROFILE https://ico-music.fanpla.jp/news/2/ · X @yoshikas000 'イコで曲作って歌います(@icoico_official)' · Instagram @yoshiko_ico 'iCOというバンドで曲を作って歌ってます' · 2027-01-25 渋谷Star Lounge「iCO FC ONLY EVENT」· 2027-02-12 心斎橋Music Club JANUS · 2027-03-23 恵比寿LIQUIDROOM「iCO ONE-MAN TOUR 2027」라인업 iCO / 吉國唯 / ヒロチカ (Eventernote 504948·495166·493689) — 기존 별칭 ヒロチカ와 같은 유닛 멤버.
TEAM_ALIASES.update({
    "かすみ草とステラ(4期生)": "かすみ草とステラ",
    "えつや": "らぶしっく",
    "藤波ななみ(海堂七音)": "ワンダーウィード天",
    "門林有羽": "SUPER☆GiRLS",
    "福島ゆか": "けっぱって東北",
    "吉國唯": "iCO",
})

# 2027-01-03 P2 중복 팀 엔트리 병합 — 표기 차이·구명으로 두 엔트리로 갈렸던 같은 팀 10건을 공식 X 표시명 정본으로 병합.
#  정본 프로필 data/idol_team_profiles.json (별칭 쪽 프로필 삭제 + 정본 aliases 등록). 근거는 각 정본 프로필 evidence.
#  · 曇りのち、 → クモリノチ。: 공식 X @Kumorinochi2024 표시명 'クモリノチ。' · 공식 IG/TikTok/YouTube 핸들·멤버 3명(おと·かい·みりん) 동일
#  · MeMeQ → ±♡（プラマイハート）: 개명(구명 MeMeQ). 공식 X @PMH_info 「10.27 新グループ ±♡(プラマイハート) としてデビュー」 · IG/TikTok/lit.link(memeq_info) 동일 · 멤버 3명 동일
#  · サークルライチ塾生 → サークルライチ塾生三期: 공식 X @CLjukusei 표시명 'サークルライチ塾生三期' · TikTok @cljukusei 동일 · 4명(翡翠·MiMYON·真白なの·アルマゲ・ドン) 동일
#  · Hi-Fi GIRLs PROJECT osaka Morpho → Morpho: 공식 X @HF_Morpho 표시명 'Morpho' (bio 〖Hi-Fi GIRLs PROJECT osaka〗 Morpho公式アカウント) · TikTok @hifi_morpho · 멤버 5명 핸들 동일
#  · Hi-Fi GIRLs PROJECT osaka Poifull → Poifull: 공식 X @HF_Poifull 표시명 'Poifull' (〖Hi-Fi GIRLs PROJECT osaka〗 Poifull公式アカウント) · TikTok @hifi_poifull · 멤버 5명 핸들 동일
#  · ちくわﾁｬﾝ → ちくわ: 공식 X @husky_chikuwa(표시명 'ちくわﾁｬﾝﾃﾞｽ') 공유 · YouTube @chikuwa_chandesu(1,590) 같은 솔로 공식 채널
#  · OS1（オーエスワン） → OS1: 공식 X @osone0820 표시명 'OS1(オーエスワン)【公式】' · lit.link/osone0820 'OS1(オーエスワン)' — 전각 괄호 표기 차이
#  · ルルメリー → RURU:MERRY: 공식 X @RURUMERRY_idol 표시명 'RURU:MERRY' · 같은 X
#  · 泡沫Lyrics → 泡沫リリックス: 공식 X @utakatalyrics 표시명 '泡沫リリックス'(うたかたリリックス) · 공식 사이트 utakata.net 동일
#  · ぱたんキュン → ばたんキュン: 공식 X @batakyun_idol 표시명 'ばたんキュン' (2020-11 개설) · 공식 표기 ばたんキュン
# 보류(병합 안 함): 大阪24区ガールズ ↔ 新生★大阪24区ガールズ(별개 편성 · 기존 보류 쌍) · 白瀬乃愛 ↔ 白瀬乃愛(政田桃子)(솔로 활동명 병행)
TEAM_ALIASES.update({
    "曇りのち、": "クモリノチ。",
    "MeMeQ": "±♡（プラマイハート）",
    "サークルライチ塾生": "サークルライチ塾生三期",
    "Hi-Fi GIRLs PROJECT osaka Morpho": "Morpho",
    "Hi-Fi GIRLs PROJECT osaka Poifull": "Poifull",
    "ちくわﾁｬﾝ": "ちくわ",
    "OS1（オーエスワン）": "OS1",
    "ルルメリー": "RURU:MERRY",
    "泡沫Lyrics": "泡沫リリックス",
    "ぱたんキュン": "ばたんキュン",
})
LIVEHOUSE_QUERY = "Amerikamura Shinsaibashi Osaka Japan"
LIVEHOUSE_TRANSIT = "🚇 막차·짐: 미도스지선 신사이바시/난바 막차 23:45~23:55 · 심야 특전회 땐 도보권 숙소 필수"

# 공개 출력에 들어가면 안 되는 내부 식별자(호실 번호)와 iCal 흔적.
# 날짜(20270202 등) 안의 숫자열은 잡지 않도록 앞뒤 숫자를 배제한다.
# 앞뒤가 로마자·숫자인 경우는 제외한다(라디오 방송국 이름 'FM802' 같은 정상 표기 오탐 방지).
# 2026-12-31 — 천 단위 콤마 표기(예: ads.html 공연 수 '2,805건' · '2,702')는 호실 번호가 아니라
# 공개 집계 숫자이므로, 바로 앞이 콤마인 경우도 제외한다.
_ROOM_NO = re.compile(r"(?<![0-9A-Za-z,])(?:70[25]|80[235])(?![0-9A-Za-z])")
_ICS_TRACE = re.compile(r"BEGIN:VCALENDAR|\.ics(?![a-z0-9])|/ical/|calendar/ical", re.I)


# --------------------------------------------------------------------------- venue master
# 회장 이름(이벤트 venue 문자열) 기준 고정 표. 주소는 동네·건물 수준, 역·도보는 각 시설 공식
# 안내 기준으로 확인한 값만 넣는다. 확인 못 한 칸은 빈 문자열로 두고 UI에서 그 줄을 숨긴다.
VENUE_MASTER = {
    "아메리카무라 DROP": {
        "name_ja": "アメリカ村 DROP",
        "address": "大阪市中央区西心斎橋2-18-9 リアライズ西心斎橋 B1F",
        "access_ko": "욧츠바시역 5번 출구 도보 3분 · 신사이바시역 7번 출구 도보 6분",
        "access_ja": "四ツ橋駅5番出口から徒歩3分・心斎橋駅7番出口から徒歩6分",
        "nearest_ko": "욧츠바시·신사이바시",
        "nearest_ja": "四ツ橋・心斎橋",
        "note_ko": "BEYOND와 같은 건물의 위층(B1F).",
        "note_ja": "BEYONDと同じビルの上階（B1F）。",
        "url": "https://www.clubdrop.jp/",
    },
    "아메리카무라 BEYOND": {
        "name_ja": "アメリカ村 BEYOND",
        "address": "大阪市中央区西心斎橋2-18-9 リアライズ西心斎橋 B2F",
        "access_ko": "욧츠바시역 5번 출구 도보 3분 · 신사이바시역 7번 출구 도보 6분",
        "access_ja": "四ツ橋駅5番出口から徒歩3分・心斎橋駅7番出口から徒歩6分",
        "nearest_ko": "욧츠바시·신사이바시",
        "nearest_ja": "四ツ橋・心斎橋",
        "note_ko": "DROP과 같은 건물의 아래층(B2F).",
        "note_ja": "DROPと同じビルの下階（B2F）。",
        "url": "https://www.beyond-osaka.jp/",
    },
    "아메리카무라 BEYOND 외": {
        "name_ja": "アメリカ村 BEYOND ほか",
        "address": "大阪市中央区西心斎橋2-18-9 リアライズ西心斎橋 B2F",
        "access_ko": "욧츠바시역 5번 출구 도보 3분 · 신사이바시역 7번 출구 도보 6분",
        "access_ja": "四ツ橋駅5番出口から徒歩3分・心斎橋駅7番出口から徒歩6分",
        "nearest_ko": "욧츠바시·신사이바시",
        "nearest_ja": "四ツ橋・心斎橋",
        "note_ko": "메인 회장은 BEYOND. 상세 일정은 공식 페이지 확인.",
        "note_ja": "メイン会場はBEYOND。詳細は公式ページを確認。",
        "url": "https://www.beyond-osaka.jp/",
    },
    "아메리카무라 FANJ twice": {
        "name_ja": "americamura FANJ twice",
        "address": "大阪市中央区西心斎橋2-18-10 アメ村ガーデンホテル B1F",
        "access_ko": "욧츠바시역 5번 출구 도보 3분 · 신사이바시역 7번 출구 도보 6분(7번 출구는 2026년 9월부터 폐쇄 중 → 욧츠바시역 5번 출구 권장)",
        "access_ja": "四ツ橋駅5番出口から徒歩3分・心斎橋駅7番出口から徒歩6分（7番出口は2026年9月から閉鎖中→四ツ橋駅5番出口推奨）",
        "nearest_ko": "욧츠바시·신사이바시",
        "nearest_ja": "四ツ橋・心斎橋",
        "note_ko": "산카쿠 공원 바로 앞, 타코야키 고가류 옆.",
        "note_ja": "三角公園の斜め前、たこ焼き甲賀流の並び。",
        "url": "http://www.fanj-twice.com/",
    },
    "신사이바시 VARON": {
        "name_ja": "心斎橋 VARON",
        "address": "大阪市中央区南船場4-4-10 辰野心斎橋ビル B1F",
        "access_ko": "신사이바시역 북쪽 11번 출구 에스컬레이터 바로 옆(도보 1분)",
        "access_ja": "心斎橋駅 北11番出口エスカレーターすぐ横（徒歩1分）",
        "nearest_ko": "신사이바시",
        "nearest_ja": "心斎橋",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.osaka-varon.jp/",
    },
    "우메다 Zeela": {
        "name_ja": "梅田 Zeela",
        "address": "大阪市北区堂山町1-5 三共梅田ビル B1F",
        "access_ko": "한큐 오사카우메다역·미도스지선 우메다역 도보권 · 히가시우메다역 인근",
        "access_ja": "阪急大阪梅田駅・御堂筋線梅田駅から徒歩圏内・東梅田駅近く",
        "nearest_ko": "우메다·히가시우메다",
        "nearest_ja": "梅田・東梅田",
        "note_ko": "",
        "note_ja": "",
        "url": "https://osaka-zeela.jp/",
    },
    # OSAKA GIRLS GIRLS circuit!! (2027-02-21) 4개 회장 서킷 — TicketDive 공식 페이지의 会場 표기.
    # 주소는 각 회장 공식/티켓 사이트 확인값(BANANA HALL 堂山町1-21 · amHALL 曽根崎2-14-17 ·
    # BANGBOO 堂山町6-5 · Zeela 堂山町1-5).
    "BANANA HALL · amhall · BANGBOO · Zeela": {
        "name_ja": "BANANA HALL / amhall / BANGBOO / Zeela",
        "address": "大阪市北区堂山町・曽根崎2（4会場）",
        "access_ko": "히가시우메다역·우메다역 도보권 (4개 회장 모두 우메다 권역)",
        "access_ja": "東梅田駅・梅田駅から徒歩圏内（4会場とも梅田エリア）",
        "nearest_ko": "우메다·히가시우메다",
        "nearest_ja": "梅田・東梅田",
        "note_ko": "4개 회장을 도는 서킷 이벤트 — 회장 간 이동 안내를 확인.",
        "note_ja": "4会場を回るサーキット形式—会場移動の案内を確認。",
        "url": "https://osaka-zeela.jp/",
    },
    "기타호리에 club vijon": {
        "name_ja": "北堀江 club vijon",
        "address": "大阪市西区北堀江1-22-3 マインズ北堀江 B1F",
        "access_ko": "나가호리쓰루미료쿠치선 니시오하시역 4번 출구 도보 2분",
        "access_ja": "長堀鶴見緑地線 西大橋駅4番出口から徒歩2分",
        "nearest_ko": "니시오하시",
        "nearest_ja": "西大橋",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.vijon.jp/",
    },
    "우메다 BANGBOO": {
        "name_ja": "梅田 BANGBOO",
        "address": "大阪市北区堂山町6-5 ペンギンスクエアビル B1·B2F",
        "access_ko": "다니마치선 히가시우메다역 도보 4분 · 미도스지선 우메다역 도보 7분 · 한큐 오사카우메다역 도보 8분",
        "access_ja": "谷町線 東梅田駅から徒歩4分・御堂筋線 梅田駅から徒歩7分・阪急大阪梅田駅から徒歩8分",
        "nearest_ko": "히가시우메다·우메다",
        "nearest_ja": "東梅田・梅田",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.bangboo.jp/",
    },
    "OSAKA MUSE": {
        "name_ja": "OSAKA MUSE",
        "address": "大阪市中央区心斎橋筋1-5-6 ミューズ389ビル",
        "access_ko": "신사이바시역 6번 출구 도보 5분 (신사이바시스지 상점가 안쪽)",
        "access_ja": "心斎橋駅6番出口から徒歩5分（心斎橋筋商店街沿い）",
        "nearest_ko": "신사이바시",
        "nearest_ja": "心斎橋",
        "note_ko": "",
        "note_ja": "",
        "url": "http://osaka.muse-live.com/",
    },
    "신사이바시 BIGCAT": {
        "name_ja": "心斎橋 BIGCAT",
        "address": "大阪市中央区西心斎橋1-6-14 BIGSTEP 4F",
        "access_ko": "신사이바시역 7번 출구 도보 3~5분 · 욧츠바시역 5번 출구 도보 3~5분",
        "access_ja": "心斎橋駅7番出口から徒歩3〜5分・四ツ橋駅5番出口から徒歩3〜5分",
        "nearest_ko": "신사이바시·욧츠바시",
        "nearest_ja": "心斎橋・四ツ橋",
        "note_ko": "BIGSTEP 4층. 신사이바시역 7번 출구도 2026년 9월부터 공사로 폐쇄 중이니 욧츠바시역 5번 출구나 신사이바시역 다른 출구를 이용.",
        "note_ja": "BIGSTEP 4F。心斎橋駅7番出口も2026年9月から閉鎖工事中のため、四ツ橋駅5番出口か心斎橋駅の別出口を利用。",
        "url": "https://bigcat-live.com/",
    },
    "Zepp Namba (OSAKA)": {
        "name_ja": "Zepp Namba (OSAKA)",
        "address": "大阪市浪速区敷津東2-1-39",
        "access_ko": "다이코쿠초역 1번 출구 도보 7분 · 에비스초역 1-B 출구 도보 10분 · 난바역 도보 12분",
        "access_ja": "大国町駅1番出口から徒歩7分・恵美須町駅1-B出口から徒歩10分・なんば駅から徒歩12分",
        "nearest_ko": "다이코쿠초·난바",
        "nearest_ja": "大国町・なんば",
        "note_ko": "락커: 건물 밖 500엔 690개(개장 전 이용 가능) · 건물 안 500엔 480개. 드링크비 ¥600 별도(공연별). 짐은 난바 숙소에 두고 오기.",
        "note_ja": "ロッカー：建物外500円690個（開場前利用可）・建物内500円480個。ドリンク代¥600別途（公演による）。スーツケースは難波の宿に預けてから。",
        "url": "https://www.zepp.co.jp/hall/namba/",
    },
    "교세라돔 오사카": {
        "name_ja": "京セラドーム大阪",
        "address": "大阪市西区千代崎3-中2-1",
        "access_ko": "돔마에치요자키역(나가호리쓰루미료쿠치선) 바로 · 돔마에역(한신난바선) 바로 · JR 다이쇼역 도보 7분 · 구조역 도보 9분",
        "access_ja": "ドーム前千代崎駅（長堀鶴見緑地線）すぐ・ドーム前駅（阪神なんば線）すぐ・JR大正駅から徒歩7分・九条駅から徒歩9分",
        "nearest_ko": "돔마에·다이쇼",
        "nearest_ja": "ドーム前・大正",
        "note_ko": "난바역에서 한신난바선으로 2정거장(도보 15~20분). 공연 종료 후 역 혼잡 — 난바 숙소가 편함.",
        "note_ja": "難波駅から阪神なんば線で2駅（徒歩15〜20分）。終演後の駅は混雑するので難波の宿が便利。",
        "url": "https://www.kyoceradome-osaka.jp/",
    },
    "도쿄돔 (Tokyo Dome)": {
        "name_ja": "東京ドーム",
        "address": "東京都文京区後楽1-3-61",
        "access_ko": "JR 스이도바시역 도보 3~5분 · 도쿄메트로 고라쿠엔역 도보 5분 · 도에이 스이도바시역 A2 출구",
        "access_ja": "JR水道橋駅から徒歩3〜5分・東京メトロ後楽園駅から徒歩5分・都営水道橋駅A2出口",
        "nearest_ko": "스이도바시·고라쿠엔",
        "nearest_ja": "水道橋・後楽園",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.tokyo-dome.co.jp/dome/",
    },
    "반테린 돔 나고야": {
        "name_ja": "バンテリンドーム ナゴヤ",
        "address": "名古屋市東区大幸南1-1-1",
        "access_ko": "지하철 메이조선 나고야돔마에야다역 1번 출구 도보 5분 · JR 오조네역 도보 15분",
        "access_ja": "地下鉄名城線 ナゴヤドーム前矢田駅1番出口から徒歩5分・JR大曽根駅から徒歩15分",
        "nearest_ko": "나고야돔마에야다",
        "nearest_ja": "ナゴヤドーム前矢田",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.nagoya-dome.co.jp/",
    },
    "아리아케 아레나": {
        "name_ja": "有明アリーナ",
        "address": "東京都江東区有明1-11-1",
        "access_ko": "유리카모메 신토요스역·아리아케테니스노모리역 도보 8분 · 린카이선 고쿠사이텐지조역 도보 17분",
        "access_ja": "ゆりかもめ 新豊洲駅・有明テニスの森駅から徒歩8分・りんかい線 国際展示場駅から徒歩17分",
        "nearest_ko": "신토요스·아리아케테니스노모리",
        "nearest_ja": "新豊洲・有明テニスの森",
        "note_ko": "",
        "note_ja": "",
        "url": "https://ariake-arena.tokyo/",
    },
    "GLION ARENA KOBE": {
        "name_ja": "GLION ARENA KOBE",
        "address": "神戸市中央区新港町2-1",
        "access_ko": "한큐·한신 고베산노미야역 도보 17~18분 · JR 산노미야역 도보 20분 · 포트라이너 포트터미널역 도보 13분",
        "access_ja": "阪急・阪神 神戸三宮駅から徒歩17〜18分・JR三ノ宮駅から徒歩20分・ポートライナー ポートターミナル駅から徒歩13分",
        "nearest_ko": "산노미야·포트터미널",
        "nearest_ja": "三宮・ポートターミナル",
        "note_ko": "산노미야역 앞 아리나 셔틀(약 5분, 성인 ¥230)과 포트루프가 편함. 주차장 없음.",
        "note_ja": "三宮駅前からアリーナシャトル（約5分・大人¥230）やポートループが便利。駐車場なし。",
        "url": "https://www.totteikobe.jp/",
    },
    "우메다 HEP FIVE B1F FIVELAB": {
        "name_ja": "梅田 HEP FIVE B1F FIVE LAB",
        "address": "大阪市北区角田町5-15 HEP FIVE B1F",
        "access_ko": "한큐 오사카우메다역 도보 3분 · JR 오사카역 도보 4분 · 미도스지선 우메다역 도보 5분",
        "access_ja": "阪急大阪梅田駅から徒歩3分・JR大阪駅から徒歩4分・御堂筋線梅田駅から徒歩5分",
        "nearest_ko": "오사카 우메다",
        "nearest_ja": "大阪梅田",
        "note_ko": "빨간 관람차 HEP FIVE 지하 1층.",
        "note_ja": "赤い観覧車のHEP FIVE 地下1階。",
        "url": "https://www.hepfive.jp/",
    },
    "난바CITY 본관 B1F POP UP NEXT": {
        "name_ja": "なんばCITY 本館B1F POP UP NEXT",
        "address": "大阪市中央区難波5-1-60 なんばCITY 本館B1F",
        "access_ko": "난카이 난바역 직결 · 미도스지선 난바역 도보 3~5분",
        "access_ja": "南海なんば駅直結・御堂筋線なんば駅から徒歩3〜5分",
        "nearest_ko": "난바",
        "nearest_ja": "なんば",
        "note_ko": "",
        "note_ja": "",
        "url": "https://nambacity.com/",
    },
    "우메다 스카이빌딩 공중정원 전망대": {
        "name_ja": "梅田スカイビル 空中庭園展望台",
        "address": "大阪市北区大淀中1-1-88 梅田スカイビル",
        "access_ko": "JR 오사카역 도보 7분 · 한큐 오사카우메다역·미도스지선 우메다역 도보 9분",
        "access_ja": "JR大阪駅から徒歩7分・阪急大阪梅田駅・御堂筋線梅田駅から徒歩9分",
        "nearest_ko": "오사카 우메다",
        "nearest_ja": "大阪梅田",
        "note_ko": "전망대 39F. 영업 9:30~22:30(최종 입장 22:00).",
        "note_ja": "展望台39F。営業9:30〜22:30（最終入場22:00）。",
        "url": "https://www.skybldg.co.jp/",
    },
    "시로구치 빌딩 1–2F (오사카 키타구)": {
        "name_ja": "シログチビル 1–2F",
        "address": "大阪市北区角田町2-15",
        "access_ko": "한큐 오사카우메다역 차야마치 출구 도보 5분 · 미도스지선 우메다역 도보 5분",
        "access_ja": "阪急大阪梅田駅 茶屋町口から徒歩5分・御堂筋線梅田駅から徒歩5分",
        "nearest_ko": "오사카 우메다",
        "nearest_ja": "大阪梅田",
        "note_ko": "입장은 계단 이용(휠체어·유아차는 스태프에게 문의).",
        "note_ja": "入場は階段を利用（車椅子・ベビーカーはスタッフへ相談）。",
        "url": "",
    },
    "시로구치 빌딩 1-2F (오사카 키타구)": {
        "name_ja": "シログチビル 1–2F",
        "address": "大阪市北区角田町2-15",
        "access_ko": "한큐 오사카우메다역 차야마치 출구 도보 5분 · 미도스지선 우메다역 도보 5분",
        "access_ja": "阪急大阪梅田駅 茶屋町口から徒歩5分・御堂筋線梅田駅から徒歩5分",
        "nearest_ko": "오사카 우메다",
        "nearest_ja": "大阪梅田",
        "note_ko": "입장은 계단 이용(휠체어·유아차는 스태프에게 문의).",
        "note_ja": "入場は階段を利用（車椅子・ベビーカーはスタッフへ相談）。",
        "url": "",
    },
    "난바 로프트 5F (난바 파크스)": {
        "name_ja": "なんばロフト（なんばパークス5F）",
        "address": "大阪市浪速区難波中2-10-70 なんばパークス 5F",
        "access_ko": "난카이 난바역 직결 · 미도스지선 난바역 도보 7분",
        "access_ja": "南海なんば駅直結・御堂筋線なんば駅から徒歩7分",
        "nearest_ko": "난바",
        "nearest_ja": "なんば",
        "note_ko": "영업 11:00~21:00.",
        "note_ja": "営業11:00〜21:00。",
        "url": "https://www.loft.co.jp/shop_list/detail.php?shop_id=47",
    },
    "타워레코드 카페 (오사카/이케부쿠로)": {
        "name_ja": "TOWER RECORDS CAFE（大阪・池袋）",
        "address": "",
        "access_ko": "",
        "access_ja": "",
        "nearest_ko": "",
        "nearest_ja": "",
        "note_ko": "지점별 개최 — 방문 전 공식 공지를 확인.",
        "note_ja": "店舗によって開催地が異なる—訪問前に公式告知を確認。",
        "url": "https://tower.jp/store/cafe",
    },
    "신사이바시 PARCO 6F": {
        "name_ja": "心斎橋PARCO 6F（THE GUEST cafe＆diner）",
        "address": "大阪市中央区心斎橋筋1-8-3 心斎橋PARCO 6F",
        "access_ko": "미도스지선 신사이바시역 4번 출구 직결",
        "access_ja": "御堂筋線心斎橋駅4番出口直結",
        "nearest_ko": "신사이바시",
        "nearest_ja": "心斎橋",
        "note_ko": "",
        "note_ja": "",
        "url": "https://shinsaibashi.parco.jp/",
    },
    "스위파라 우메다점 등 전국 10점": {
        "name_ja": "スイーツパラダイス 梅田店 ほか全国10店舗",
        "address": "大阪市北区角田町5-1 梅田楽天地ビル2F（梅田店）",
        "access_ko": "각 노선 우메다역 도보 약 7분 · 한큐 오사카우메다역 228m",
        "access_ja": "各線梅田駅から徒歩約7分・阪急大阪梅田駅228m",
        "nearest_ko": "오사카 우메다",
        "nearest_ja": "大阪梅田",
        "note_ko": "콜라보 예약은 전용 앱에서.",
        "note_ja": "コラボ予約は専用アプリから。",
        "url": "https://www.sweets-paradise.jp/shop/umeda/",
    },
    "DROP · FANJ twice · BEYOND": {
        "name_ja": "アメリカ村 DROP / FANJ twice / BEYOND",
        "address": "大阪市中央区西心斎橋2-18-9〜10（3会場とも徒歩1〜3分）",
        "access_ko": "욧츠바시역 5번 출구 도보 3분 (3개 회장 모두 도보권)",
        "access_ja": "四ツ橋駅5番出口から徒歩3分（3会場とも徒歩圏内）",
        "nearest_ko": "욧츠바시·신사이바시",
        "nearest_ja": "四ツ橋・心斎橋",
        "note_ko": "서킷 이벤트 — 회장 간 이동이 있으니 팔찌 교환 장소를 먼저 확인.",
        "note_ja": "サーキット形式—会場移動があるのでリストバンド交換場所を先に確認。",
        "url": "https://www.clubdrop.jp/",
    },
    "난바 마루이 1F": {
        "name_ja": "なんばマルイ 1F",
        "address": "大阪市中央区難波3-8-9 なんばマルイ 1F",
        "access_ko": "미도스지선 난바역 1번 출구 도보 1분 · 난카이 난바역 도보 2~4분",
        "access_ja": "御堂筋線なんば駅1番出口から徒歩1分・南海なんば駅から徒歩2〜4分",
        "nearest_ko": "난바",
        "nearest_ja": "なんば",
        "note_ko": "",
        "note_ja": "",
        "url": "",
    },
    "일본 무도관": {
        "name_ja": "日本武道館",
        "address": "東京都千代田区北の丸公園2-3",
        "access_ko": "도쿄메트로 도자이선·한조몬선·도에이 신주쿠선 구단시타역 2번 출구 도보 5분",
        "access_ja": "東京メトロ東西線・半蔵門線・都営新宿線 九段下駅2番出口から徒歩5分",
        "nearest_ko": "구단시타",
        "nearest_ja": "九段下",
        "note_ko": "주차장 없음.",
        "note_ja": "駐車場なし。",
        "url": "https://www.nipponbudokan.or.jp/",
    },
    "그랜드 큐브 오사카": {
        "name_ja": "グランキューブ大阪（大阪国際会議場）",
        "address": "大阪市北区中之島5-3-51",
        "access_ko": "게이한 나카노시마선 나카노시마역 2번 출구 바로 · JR 오사카역에서 셔틀버스 약 15분",
        "access_ja": "京阪中之島線 中之島駅2番出口すぐ・JR大阪駅からシャトルバス約15分",
        "nearest_ko": "나카노시마",
        "nearest_ja": "中之島",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.gco.co.jp/",
    },
    "요요기 국립경기장 제1체육관": {
        "name_ja": "国立代々木競技場 第一体育館",
        "address": "東京都渋谷区神南2-1-1",
        "access_ko": "JR 하라주쿠역 도보 5분 · 도쿄메트로 메이지진구마에역 도보 5분 · 시부야역 도보 15분",
        "access_ja": "JR原宿駅から徒歩5分・東京メトロ明治神宮前駅から徒歩5分・渋谷駅から徒歩15分",
        "nearest_ko": "하라주쿠·메이지진구마에",
        "nearest_ja": "原宿・明治神宮前",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.jpnsport.go.jp/yoyogi/",
    },
    "요요기 제1체육관": {
        "name_ja": "国立代々木競技場 第一体育館",
        "address": "東京都渋谷区神南2-1-1",
        "access_ko": "JR 하라주쿠역 도보 5분 · 도쿄메트로 메이지진구마에역 도보 5분 · 시부야역 도보 15분",
        "access_ja": "JR原宿駅から徒歩5分・東京メトロ明治神宮前駅から徒歩5分・渋谷駅から徒歩15分",
        "nearest_ko": "하라주쿠·메이지진구마에",
        "nearest_ja": "原宿・明治神宮前",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.jpnsport.go.jp/yoyogi/",
    },
    "요요기 국립경기장": {
        "name_ja": "国立代々木競技場 第一体育館",
        "address": "東京都渋谷区神南2-1-1",
        "access_ko": "JR 하라주쿠역 도보 5분 · 도쿄메트로 메이지진구마에역 도보 5분 · 시부야역 도보 15분",
        "access_ja": "JR原宿駅から徒歩5分・東京メトロ明治神宮前駅から徒歩5分・渋谷駅から徒歩15分",
        "nearest_ko": "하라주쿠·메이지진구마에",
        "nearest_ja": "原宿・明治神宮前",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.jpnsport.go.jp/yoyogi/",
    },
    "요코하마 아레나": {
        "name_ja": "横浜アリーナ",
        "address": "横浜市港北区新横浜3-10",
        "access_ko": "신요코하마역 7·8번 출구 도보 4분 · JR 신요코하마역 북쪽 출구 도보 5분",
        "access_ja": "新横浜駅7・8番出口から徒歩4分・JR新横浜駅 北口から徒歩5分",
        "nearest_ko": "신요코하마",
        "nearest_ja": "新横浜",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.yokohama-arena.co.jp/",
    },
    "카나데비아 홀": {
        "name_ja": "Kanadevia Hall（東京ドームシティ）",
        "address": "東京都文京区後楽1-3-61 ミーツポート 1F",
        "access_ko": "JR 스이도바시역 동쪽 출구 도보 3~5분 · 도쿄메트로 고라쿠엔역 도보 5분",
        "access_ja": "JR水道橋駅 東口から徒歩3〜5分・東京メトロ後楽園駅から徒歩5分",
        "nearest_ko": "스이도바시·고라쿠엔",
        "nearest_ja": "水道橋・後楽園",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.tokyo-dome.co.jp/tdc-hall/",
    },
    "JANUS · MUSE · SOMA · CLAPPER": {
        "name_ja": "心斎橋JANUS / OSAKA MUSE / THE LIVE HOUSE soma / 心斎橋CLAPPER",
        "address": "大阪市中央区東心斎橋・心斎橋筋（4会場）",
        "access_ko": "나가호리바시역·신사이바시역 도보 3~8분 (4개 회장 모두 도보권)",
        "access_ja": "長堀橋駅・心斎橋駅から徒歩3〜8分（4会場とも徒歩圏内）",
        "nearest_ko": "나가호리바시·신사이바시",
        "nearest_ja": "長堀橋・心斎橋",
        "note_ko": "서킷 이벤트 — 리스트밴드 교환은 OSAKA MUSE가 있는 뮤즈389 빌딩 앞에서.",
        "note_ja": "サーキット形式—リストバンド交換はOSAKA MUSEのミューズ389ビル前で。",
        "url": "https://janusosaka.com/",
    },
    "LUCUA SOUTH 11F SUKI PLACE": {
        "name_ja": "ルクア サウス 11F SUKI PLACE",
        "address": "大阪市北区梅田3-1-1 ルクア サウス 11F",
        "access_ko": "JR 오사카역 직결 도보 1분 · 미도스지선 우메다역 도보 2분",
        "access_ja": "JR大阪駅直結 徒歩1分・御堂筋線梅田駅から徒歩2分",
        "nearest_ko": "오사카 우메다",
        "nearest_ja": "大阪梅田",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.lucua.jp/",
    },
    # 2027-01-02 — Stray Kids WINTER POPUP STORE 2027 (오사카 회장).
    # 공식 액세스: https://www.qs-mall.jp/abeno/access/ · SHIBUYA109阿倍野店: https://shibuya109.jp/otherstore/
    #   Osaka Metro 御堂筋線・谷町線 天王寺駅12号出口より直結 徒歩2分 · JR天王寺駅南口から徒歩3分.
    "아베노 큐즈몰 2F SHIBUYA109 아베노점 DISP!!!": {
        "name_ja": "あべのキューズモール 2F SHIBUYA109阿倍野店 DISP!!!",
        "address": "大阪市阿倍野区阿倍野筋1-6-1 あべのキューズモール 2F",
        "access_ko": "Osaka Metro 미도스지선·다니마치선 덴노지역 12번 출구 직결 도보 2분 · JR 덴노지역 남쪽 출구 도보 3분",
        "access_ja": "Osaka Metro 御堂筋線・谷町線 天王寺駅12号出口より直結 徒歩2分・JR天王寺駅南口から徒歩3分",
        "nearest_ko": "덴노지",
        "nearest_ja": "天王寺",
        "note_ko": "LUCKY CHANCE는 같은 건물 1F 오픈 광장 북측.",
        "note_ja": "LUCKY CHANCEは同じビル1F 吹き抜け北側。",
        "url": "https://shibuya109.jp/otherstore/",
    },
    "미즈호 PayPay 돔 후쿠오카": {
        "name_ja": "みずほPayPayドーム福岡",
        "address": "福岡市中央区地行浜2-2-2",
        "access_ko": "후쿠오카시 지하철 도진마치역 3번 출구 도보 15분",
        "access_ja": "福岡市地下鉄 唐人町駅3番出口から徒歩15分",
        "nearest_ko": "도진마치",
        "nearest_ja": "唐人町",
        "note_ko": "콘서트 당일 텐진·하카타 버스터미널에서 직행 임시버스 운행.",
        "note_ja": "コンサート開催日は天神・博多バスターミナルから直行臨時バスを運行。",
        "url": "https://www.softbankhawks.co.jp/stadium/",
    },
    "마쿠하리 이벤트홀": {
        "name_ja": "幕張メッセ イベントホール",
        "address": "千葉市美浜区中瀬2-1 幕張メッセ",
        "access_ko": "JR 게이요선 가이힌마쿠하리역 도보 약 5분",
        "access_ja": "JR京葉線 海浜幕張駅から徒歩約5分",
        "nearest_ko": "가이힌마쿠하리",
        "nearest_ja": "海浜幕張",
        "note_ko": "",
        "note_ja": "",
        "url": "https://www.m-messe.co.jp/",
    },
    "오사카조 홀": {
        "name_ja": "大阪城ホール",
        "address": "大阪市中央区大阪城3-1",
        "access_ko": "JR 오사카조코엔역 도보 5분 · 나가호리쓰루미료쿠치선 오사카비즈니스파크역 도보 5분",
        "access_ja": "JR大阪城公園駅から徒歩5分・長堀鶴見緑地線 大阪ビジネスパーク駅から徒歩5分",
        "nearest_ko": "오사카조코엔·오사카비즈니스파크",
        "nearest_ja": "大阪城公園・大阪ビジネスパーク",
        "note_ko": "주차장 없음.",
        "note_ja": "駐車場なし。",
        "url": "https://www.osaka-johall.com/",
    },
}

# 🇰🇷 서울·부산 K-POP 공연장 마스터 — 주소는 도로명 주소, name_ja/address_ja 는 JA 표시용.
# map_name 은 Google Maps 검색 질의에 쓰는 공식 명칭(한국어).
KOREA_VENUE_MASTER = {
    "올림픽공원 KSPO DOME": {
        "name_ja": "KSPOドーム（オリンピック体操競技場）",
        "map_name": "KSPO DOME",
        "address": "서울특별시 송파구 올림픽로 424",
        "address_ja": "ソウル特別市 松坡区 オリンピック路 424",
        "note_ko": "", "note_ja": "",
        "url": "https://www.olympicpark.or.kr/",
    },
    "올림픽공원 티켓링크 라이브 아레나": {
        "name_ja": "チケットリンク・ライブアリーナ（オリンピック公園）",
        "map_name": "티켓링크 라이브 아레나",
        "address": "서울특별시 송파구 올림픽로 424",
        "address_ja": "ソウル特別市 松坡区 オリンピック路 424",
        "note_ko": "", "note_ja": "",
        "url": "https://www.olympicpark.or.kr/",
    },
    "올림픽공원 올림픽홀": {
        "name_ja": "オリンピック公園 オリンピックホール",
        "map_name": "올림픽공원 올림픽홀",
        "address": "서울특별시 송파구 올림픽로 424",
        "address_ja": "ソウル特別市 松坡区 オリンピック路 424",
        "note_ko": "", "note_ja": "",
        "url": "https://www.olympicpark.or.kr/",
    },
    "고척스카이돔": {
        "name_ja": "高尺スカイドーム",
        "map_name": "고척스카이돔",
        "address": "서울특별시 구로구 경인로 430",
        "address_ja": "ソウル特別市 九老区 京仁路 430",
        "note_ko": "", "note_ja": "",
        "url": "https://www.heroesbaseball.co.kr/heroes/stadium/location.do",
    },
    "고려대학교 화정체육관": {
        "name_ja": "高麗大学校 華正体育館（ファジョン・タイガードーム）",
        "map_name": "고려대학교 화정체육관",
        "address": "서울특별시 성북구 안암로 145",
        "address_ja": "ソウル特別市 城北区 安岩路 145",
        "note_ko": "", "note_ja": "",
        "url": "",
    },
    "세종대학교 대양홀": {
        "name_ja": "世宗大学校 大陽ホール",
        "map_name": "세종대학교 대양홀",
        "address": "서울특별시 광진구 능동로 209",
        "address_ja": "ソウル特別市 広津区 陵洞路 209",
        "note_ko": "", "note_ja": "",
        "url": "",
    },
    "KBS ARENA": {
        "name_ja": "KBSアリーナ",
        "map_name": "KBS ARENA",
        "address": "서울특별시 강서구 공항대로 376",
        "address_ja": "ソウル特別市 江西区 空港大路 376",
        "note_ko": "", "note_ja": "",
        "url": "",
    },
    "KBS 부산홀": {
        "name_ja": "KBS釜山ホール",
        "map_name": "KBS 부산홀",
        "address": "부산광역시 수영구 수영로 429",
        "address_ja": "釜山広域市 水営区 水営路 429",
        "note_ko": "", "note_ja": "",
        "url": "",
    },
    "벡스코 제1전시장 1·2홀": {
        "name_ja": "BEXCO 第1展示場 1・2ホール",
        "map_name": "벡스코",
        "address": "부산광역시 해운대구 APEC로 55",
        "address_ja": "釜山広域市 海雲台区 APEC路 55",
        "note_ko": "", "note_ja": "",
        "url": "https://www.bexco.co.kr/",
    },
    "벡스코 제1전시장 1홀": {
        "name_ja": "BEXCO 第1展示場 1ホール",
        "map_name": "벡스코",
        "address": "부산광역시 해운대구 APEC로 55",
        "address_ja": "釜山広域市 海雲台区 APEC路 55",
        "note_ko": "", "note_ja": "",
        "url": "https://www.bexco.co.kr/",
    },
    "벡스코": {
        "name_ja": "BEXCO（ベクスコ）",
        "map_name": "벡스코",
        "address": "부산광역시 해운대구 APEC로 55",
        "address_ja": "釜山広域市 海雲台区 APEC路 55",
        "note_ko": "", "note_ja": "",
        "url": "https://www.bexco.co.kr/",
    },
    # ↓ 2026-12-26 한국 K-POP 자동 수집(scripts/idol_korea_sources.py)에서 새로 만난 회장 — 주소는 공식 페이지 확인.
    "일산 킨텍스 (KINTEX)": {
        "name_ja": "KINTEX（韓国・高陽）",
        "map_name": "KINTEX",
        "address": "경기도 고양시 일산서구 킨텍스로 217-60",
        "address_ja": "京畿道 高陽市 一山西区 キンテックス路 217-60",
        "note_ko": "제1전시장 주소 · 제2전시장은 킨텍스로 217-59.",
        "note_ja": "第1展示場の住所・第2展示場はキンテックス路217-59。",
        "url": "https://www.kintex.com/",
    },
    "인스파이어 아레나 (INSPIRE Arena)": {
        "name_ja": "INSPIREアリーナ（仁川）",
        "map_name": "인스파이어 아레나",
        "address": "인천광역시 영종구 공항문화로 127",
        "address_ja": "仁川広域市 永宗区 空港文化路 127",
        "note_ko": "2026년 인천 중구에서 영종구로 분구(주소 표기 변경). 2026-12 공식 명칭은 '네이버 아레나 앳 인스파이어(NAVER ARENA at INSPIRE)'.",
        "note_ja": "2026年に仁川・中区から永宗区へ分区（住所表記変更）。2026年12月の公式名称は「NAVER ARENA at INSPIRE」。",
        "url": "https://www.inspireresorts.com/ko/entertainment/inspire-arena/featured-performances",
    },
    "연세대학교 대강당": {
        "name_ja": "延世大学校 大講堂",
        "map_name": "연세대학교 대강당",
        "address": "서울특별시 서대문구 연세로 50",
        "address_ja": "ソウル特別市 西大門区 延世路 50",
        "note_ko": "", "note_ja": "",
        "url": "https://www.yonsei-arts.com/",
    },
    "큐브컨벤션센터": {
        "name_ja": "CUBE CONVENTION CENTER（クーブコンベンション）",
        "map_name": "큐브컨벤션센터",
        "address": "서울특별시 마포구 상암산로 34 디지털큐브 3F",
        "address_ja": "ソウル特別市 麻浦区 上岩山路 34 デジタルキューブ3F",
        "note_ko": "상암 DMC · CCC스테이지.", "note_ja": "上岩DMC・CCCステージ。",
        "url": "https://cube-convention.com/",
    },
    "경희대학교 평화의전당": {
        "name_ja": "慶熙大学校 平和の殿堂",
        "map_name": "경희대학교 평화의전당",
        "address": "서울특별시 동대문구 경희대로 26",
        "address_ja": "ソウル特別市 東大門区 慶熙大路 26",
        "note_ko": "", "note_ja": "",
        "url": "https://khugpp.khu.ac.kr/",
    },
    "가빈아트홀": {
        "name_ja": "GBカビンアートホール",
        "map_name": "가빈아트홀",
        "address": "서울특별시 강남구 삼성로 534 B2",
        "address_ja": "ソウル特別市 江南区 三成路 534 B2",
        "note_ko": "9호선 삼성중앙역 5번 출구 도보 약 5분.",
        "note_ja": "9号線サムソン中央駅5番出口から徒歩約5分。",
        "url": "https://gabin-arthall.com/",
    },
    "코엑스 아티움": {
        "name_ja": "COEXアーティウム（コエックス）",
        "map_name": "코엑스 아티움",
        "address": "서울특별시 강남구 영동대로 513",
        "address_ja": "ソウル特別市 江南区 永東大路 513",
        "note_ko": "", "note_ja": "",
        "url": "https://www.coexartium.co.kr/",
    },
    "블루스퀘어": {
        "name_ja": "ブルースクエア",
        "map_name": "블루스퀘어",
        "address": "서울특별시 용산구 이태원로 294",
        "address_ja": "ソウル特別市 龍山区 梨泰院路 294",
        "note_ko": "6호선 한강진역 2·3번 출구 연결통로.",
        "note_ja": "6号線ハンガンジン駅2・3番出口の連絡通路。",
        "url": "https://www.bluesquare.kr/",
    },
    "명화라이브홀": {
        "name_ja": "明華ライブホール",
        "map_name": "명화라이브홀",
        "address": "서울특별시 영등포구 버드나루로 30",
        "address_ja": "ソウル特別市 永登浦区 ポドゥナル路 30",
        "note_ko": "", "note_ja": "",
        "url": "https://www.mhlivehall.kr/",
    },
}
_VENUE_MASTERS = (VENUE_MASTER, KOREA_VENUE_MASTER)
_VENUE_MASTER_KEYS = sorted(list(VENUE_MASTER) + list(KOREA_VENUE_MASTER), key=len, reverse=True)


def venue_info(venue: str):
    """회장 이름 → VENUE_MASTER(일본) 또는 KOREA_VENUE_MASTER(한국) 항목(없으면 None)."""
    if not venue:
        return None
    v = str(venue).strip()
    for master in _VENUE_MASTERS:
        if v in master:
            return master[v]
    for key in _VENUE_MASTER_KEYS:
        if v.startswith(key) or key in v:
            for master in _VENUE_MASTERS:
                if key in master:
                    return master[key]
    return None


# --------------------------------------------------------------------------- Google Maps
# 회장(venue) → Google Maps 검색 링크. 마스터에 주소(address)가 있으면 「주소 + 회장명」,
# 없으면 「회장명 + 지역」으로 검색 질의를 만든다. 온라인·미정·복수 회장·비공개 등
# 지도로 열 수 없는 표기는 링크를 만들지 않는다(엉뚱한 지도 링크 금지).
_VENUE_MAP_SKIP = re.compile(
    r"(미확인|미정|추후|발표|온라인|オンライン|配信|某所|付近|참가자|参加者|会場詳細|비공개|非公開"
    r"|ほか| 등 |복수|여러\s*곳| · |\s외$|\s外$)")
_REGION_MAP_HINT = {"osaka": "大阪", "kobe": "兵庫", "tokyo": "東京",
                    "korea": "대한민국", "seoul": "서울", "busan": "부산"}
# 이벤트 city 슬러그 → Google Maps 지역 힌트. region 5분류보다 세밀한 도시를 살린다.
CITY_MAP_HINT = {
    "tokyo": "東京", "chiba": "千葉", "saitama": "埼玉", "yokohama": "横浜", "kawasaki": "川崎",
    "osaka": "大阪", "kobe": "兵庫", "fukuoka": "福岡", "nagoya": "名古屋", "aichi": "愛知",
    "sapporo": "札幌", "sendai": "仙台", "shizuoka": "静岡", "takamatsu": "香川",
    "okinawa": "沖縄", "oita": "大分", "miyagi": "宮城", "kanazawa": "石川",
}
_VENUE_ADDRESS_LIKE = re.compile(r"(都|道|府|県).*(市|区|町|村)")
# 회장 이름에 이미 지역 단서가 있으면 이벤트 분류(region)보다 그것을 우선한다.
_AREA_HINTS = (
    (re.compile(r"(原宿|秋葉原|渋谷|新宿|池袋|東京|横浜|新横浜|品川|上野|下北沢|有明|水道橋|後楽園|九段下|お台場)"), "東京"),
    (re.compile(r"(神戸|三ノ宮|三宮|尼崎|新長田)"), "兵庫"),
    (re.compile(r"(名古屋|ナゴヤ|今池|大須|金山)"), "名古屋"),
    (re.compile(r"(福岡|博多|天神|唐人町)"), "福岡"),
    (re.compile(r"(大阪|心斎橋|梅田|難波|なんば|堺筋|堺東|阿倍野|十三|江坂|長堀|堀江|日本橋|天王寺|住之江|淡路町)"), "大阪"),
)
MAP_SEARCH_ENDPOINT = "https://www.google.com/maps/search/?api=1&query="


def _venue_area_hint(venue: str, region: str = "", city: str = "") -> str:
    """회장 이름에 보이는 지역명 → 없으면 이벤트 city → 없으면 region 기준 지역명."""
    for rx, hint in _AREA_HINTS:
        if rx.search(venue):
            return hint
    ct = str(city or "").strip().lower()
    if ct in CITY_MAP_HINT:
        return CITY_MAP_HINT[ct]
    reg = str(region or "").strip().lower()
    return _REGION_MAP_HINT.get(reg, "日本")


def venue_map_query(venue: str, region: str = "", city: str = "", venue_query: str = "") -> str:
    """회장 문자열 → Google Maps 검색 질의. 지도로 열 수 없으면 빈 문자열.

    venue_query(데이터의 영어 회장 질의, 예: 'Makuhari Messe Chiba Japan')가 있으면
    그것을 우선한다 — 한국어 회장명만으로는 지방 도시 회장을 찾기 어렵기 때문.
    """
    v = str(venue or "").strip()
    if not v or _VENUE_MAP_SKIP.search(v):
        return ""
    q = str(venue_query or "").strip()
    if q:
        return q
    vinfo = venue_info(v)
    if vinfo:
        address = (vinfo.get("address") or "").strip()
        if not address:
            return ""  # 마스터에 있지만 주소 미확인(복수 지점 등) → 생략
        name = (vinfo.get("map_name") or vinfo.get("name_ja") or v).strip()
        return ("%s %s" % (address, name)).strip()
    if _VENUE_ADDRESS_LIKE.search(v):
        return v  # 회장 문자열 자체가 주소
    hint = _venue_area_hint(v, region, city)
    if hint in v:
        return v
    return ("%s %s" % (v, hint)).strip()


def venue_map_url(venue: str, region: str = "", city: str = "", venue_query: str = "") -> str:
    """회장 → Google Maps 검색 URL(공식 map_url 이 있으면 그것). 없으면 빈 문자열."""
    v = str(venue or "").strip()
    if not v or _VENUE_MAP_SKIP.search(v):
        return ""
    vinfo = venue_info(v)
    if vinfo and str(vinfo.get("map_url") or "").startswith("https://"):
        return vinfo["map_url"]
    q = venue_map_query(v, region, city, venue_query)
    if not q:
        return ""
    return MAP_SEARCH_ENDPOINT + quote(q, safe="")


MAP_LABEL_KO = "📍 지도"
MAP_LABEL_JA = "🗺️ Googleマップ"

# 미니앱은 고유 링크 100개 상한이 있어 Google Maps 칩을 핵심 회장 7곳만 싣는다
# (기존 미니앱 카드에 들어 있던 회장과 동일한 목록).
MINI_MAP_VENUE_KEYS = {
    "아메리카무라 BEYOND", "아메리카무라 DROP", "Zepp Namba (OSAKA)",
    "아메리카무라 FANJ twice", "교세라돔 오사카",
}


def _mini_map_allowed(venue) -> bool:
    v = str(venue or "").strip()
    if v in MINI_MAP_VENUE_KEYS:
        return True
    info = venue_info(v)
    if info:
        for k, val in VENUE_MASTER.items():
            if val is info:
                return k in MINI_MAP_VENUE_KEYS
    return False


def venue_map_chip(venue: str, region: str = "", cls: str = "", mini: bool = False,
                   city: str = "", venue_query: str = "") -> str:
    """Google Maps 로 열기 미니 칩. 지도로 열 수 없는 회장이면 빈 문자열."""
    if mini and not _mini_map_allowed(venue):
        return ""
    url = venue_map_url(venue, region, city, venue_query)
    if not url:
        return ""
    return ('<a class="venue-map-link%s" href="%s" target="_blank" rel="noopener noreferrer">'
            '<span data-ko="%s" data-ja="%s">%s</span></a>'
            % ((" " + cls) if cls else "", esc(url), MAP_LABEL_KO, MAP_LABEL_JA, MAP_LABEL_KO))



class SourceError(RuntimeError):
    """빈방 원본(시트/iCal)을 믿을 수 없을 때. 시트·파일을 건드리지 않고 멈춘다."""


def scrub(text) -> str:
    """로그에 URL·토큰이 새지 않게 지운다."""
    s = str(text or "")
    s = re.sub(r"https?://\S+", "<url>", s)
    return s[:300]


def esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def load_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


# --------------------------------------------------------------------------- 언어 표시 레이어 (KO ↔ JA)
EVENT_I18N_PATH = os.path.join(BASE, "data", "idol_events_i18n.json")
_EVENT_I18N = None

# sync 스크립트가 생성하는 한국어 문구의 일본어 표시(JA 모드). 자동 수집 데이터의 일본어 원문은 그대로 JA.
GEN_JA = {
    "자동 수집 · 최신 정보는 공식 페이지에서 확인": "自動収集・最新情報は公式ページで確認",
    "최신 정보는 공식 페이지에서 확인": "最新情報は公式ページで確認",
    "공식 스케줄 확인": "公式スケジュール確認",
    # 2026-12-27 세나님 지시(#107877): "자동 수집" 문구 폐지 — 포털은 출처 표기(tourJa 를 직접 붙임), 라이브하우스는 "공식 스케줄".
    "공식 스케줄": "公式スケジュール",
    "지하아이돌": "地下アイドル", "일본 아이돌": "日本アイドル", "오시카츠": "推し活", "K-POP": "K-POP",
    "아메무라": "アメ村", "우메다": "梅田", "기타호리에": "北堀江", "신사이바시": "신사이바시",
    "난바": "難波", "오사카": "大阪", "고베": "神戸", "도쿄": "東京", "도쿄권": "東京圏",
    "덴노지·아베노": "天王寺・阿倍野",
    "요코하마": "横浜", "나고야": "名古屋", "후쿠오카": "福岡", "오사카·도쿄": "大阪・東京",
    "우메다·신주쿠": "梅田・新宿", "교토": "京都", "사이타마": "埼玉", "지바": "千葉",
    "삿포로": "札幌", "가와사키": "川崎", "아이치": "愛知", "센다이": "仙台", "시즈오카": "静岡",
    "다카마쓰": "高松", "오키나와": "沖縄", "오이타": "大分", "미야기": "宮城", "가나자와": "金沢",
    "회장 미확인": "会場未確認", "공식 페이지": "公式ページ", "티켓": "チケット",
    "공식 일정 확인": "公式スケジュール確認", "시간 미확인": "時間未確認", "팀 정보": "チーム情報",
    "지하": "地下", "메이저": "メジャー", "남성": "男性", "여성": "女性", "혼성": "混成",
    "라이브 이벤트 주변 추천 숙소 · 이동 포인트": "ライブイベント周辺のおすすめ宿・アクセス",
    # 구 표기(이전 데이터·제보)도 새 일본어 표기로 흡수한다.
    "추천 숙소 · 이동 포인트": "ライブイベント周辺のおすすめ宿・アクセス",
}
_GEN_JA_KEYS = sorted(GEN_JA, key=len, reverse=True)

# 2026-12-27 세나님 지시: 자동 수집 카드의 '메모: 자동 수집 · …' 내부 문구는 화면에 싣지 않는다.
# 기본 안내문('최신 정보는 공식 페이지에서 확인')은 '메모:' 라벨 없이 시간 줄 뒤에 자연스럽게 잇는다.
AUTO_TICKET_NOTE_KO = "최신 정보는 공식 페이지에서 확인"
AUTO_TICKET_NOTE_JA = "最新情報は公式ページで確認"
_LEGACY_AUTO_NOTE_KO = ("자동 수집 · 최신 정보는 공식 페이지에서 확인",
                       "자동 수집·최신 정보는 공식 페이지에서 확인")
_LEGACY_AUTO_NOTE_JA = "自動収集・最新情報は公式ページで確認"


def clean_ticket_note(text) -> str:
    """카드 상세의 메모(ticketNote)에서 내부 수집 문구('자동 수집 · ')를 뺀 표시 문자열."""
    s = "" if text is None else str(text).strip()
    if not s:
        return ""
    if s in _LEGACY_AUTO_NOTE_KO:
        return AUTO_TICKET_NOTE_KO
    if s == _LEGACY_AUTO_NOTE_JA:
        return AUTO_TICKET_NOTE_JA
    s = s.replace("자동 수집 · ", "").replace("자동 수집·", "").strip()
    if s.startswith("自動収集・"):
        s = s[len("自動収集・"):].strip()
    return s


def is_generic_ticket_note(note_ko, note_ja) -> bool:
    """'최신 정보는 공식 페이지에서 확인' 기본 안내문인지 — '메모:' 라벨 없이 잇는다."""
    return (str(note_ko or "").strip() == AUTO_TICKET_NOTE_KO
            or str(note_ja or "").strip() == AUTO_TICKET_NOTE_JA)


# 2026-12-27 세나님 지시(#107877) — “자동 수집” 문구 전면 폐지.
# 옛 포털 tour: '전국 아이돌 일정 포털 자동 수집 (이름)' / '全国アイドル日程ポータル自動収集（名前）'
# → '출처: 한국어 출처명' / '出典：名前'. 옛 라이브하우스 tour: '{회장} 공식 스케줄 자동 수집' → '{회장} 공식 스케줄'.
_OLD_PORTAL_TOUR_KO_RE = re.compile(r"^전국 아이돌 일정 포털 자동 수집\s*\((.+)\)$")
_OLD_PORTAL_TOUR_JA_RE = re.compile(r"^全国アイドル日程ポータル自動収集\s*（(.+)）$")
_OLD_LIVEHOUSE_TOUR_KO_RE = re.compile(r"\s*공식 스케줄 자동 수집$")
_OLD_LIVEHOUSE_TOUR_JA_RE = re.compile(r"\s*公式スケジュール自動収集$")
_OLD_AUTO_SEARCH_TOKEN_RE = re.compile(r"\s*지하아이돌\s*자동\s*수집")


def normalize_collector_tours(events) -> int:
    """옛 "자동 수집" 문구(포털·라이브하우스)를 출처 표기로 바꿔 준다.

    · 포털 : '전국 아이돌 일정 포털 자동 수집 (이름)' → KO '출처: 한국어 출처명' / JA '出典：名前'
    · 회장 : '{회장} 공식 스케줄 자동 수집' → KO '{회장} 공식 스케줄' / JA '{회장} 公式スケジュール'
    · data-search 에 붙던 '지하아이돌 자동수집' 토큰도 뺀다.
    이미 요금·메모가 붙은 tour(EVENT_FIELD_PATCHES 결과 — AIR FES·1/7 アイドル好き·12/29 IDOORLOVES 등)는
    옛 패턴과 맞지 않으므로 건드리지 않는다. 바뀐 이벤트 수를 돌려준다.
    """
    changed = 0
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        touched = False
        tour = str(ev.get("tour") or "").strip()
        tour_ja = str(ev.get("tourJa") or "").strip()
        m = _OLD_PORTAL_TOUR_KO_RE.match(tour)
        if m:
            src_ja = m.group(1).strip()
            ev["tour"] = "출처: %s" % (_PORTAL_KO_BY_JA.get(src_ja) or src_ja)
            ev["tourJa"] = "出典：%s" % src_ja
            touched = True
        elif _OLD_PORTAL_TOUR_JA_RE.match(tour_ja):
            src_ja = _OLD_PORTAL_TOUR_JA_RE.match(tour_ja).group(1).strip()
            if not tour or tour == tour_ja:
                ev["tour"] = "출처: %s" % (_PORTAL_KO_BY_JA.get(src_ja) or src_ja)
            ev["tourJa"] = "出典：%s" % src_ja
            touched = True
        else:
            if _OLD_LIVEHOUSE_TOUR_KO_RE.search(tour):
                ev["tour"] = _OLD_LIVEHOUSE_TOUR_KO_RE.sub(" 공식 스케줄", tour)
                touched = True
            if _OLD_LIVEHOUSE_TOUR_JA_RE.search(tour_ja):
                ev["tourJa"] = _OLD_LIVEHOUSE_TOUR_JA_RE.sub(" 公式スケジュール", tour_ja)
                touched = True
        search = ev.get("search")
        if isinstance(search, str) and _OLD_AUTO_SEARCH_TOKEN_RE.search(search):
            ev["search"] = _OLD_AUTO_SEARCH_TOKEN_RE.sub("", search).strip()
            touched = True
        if touched:
            changed += 1
    return changed


def load_event_i18n() -> dict:
    """data/idol_events_i18n.json — 수동 일정 KO→JA 표시 번역표."""
    global _EVENT_I18N
    if _EVENT_I18N is None:
        try:
            doc = load_json(EVENT_I18N_PATH)
        except Exception:  # noqa: BLE001 - 번역표가 없어도 페이지는 생성
            doc = {}
        _EVENT_I18N = doc if isinstance(doc, dict) else {}
    return _EVENT_I18N


def _gen_ja(text: str) -> str:
    """생성 한국어 문구를 JA 표시로 바꾼다(부분 치환 포함)."""
    s = "" if text is None else str(text)
    if not s:
        return ""
    if s in GEN_JA:
        return GEN_JA[s]
    out = s
    for k in _GEN_JA_KEYS:
        if k in out:
            out = out.replace(k, GEN_JA[k])
    if "자동 수집" in s or "일정 포털" in s:
        out = out.replace("(", "（").replace(")", "）").replace(" （", "（")
    return out


_HG_INIT = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_HG_VOW = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_HG_KANA_INIT = ["カ", "ッカ", "ナ", "タ", "ッタ", "ラ", "マ", "パ", "ッパ", "サ", "ッサ", "", "チャ", "ッチャ", "チャ", "カ", "タ", "パ", "ハ"]
_HG_KANA_VOW = ["ア", "エ", "ヤ", "イェ", "オ", "エ", "ヨ", "イェ", "オ", "ワ", "ウェ", "ウェ", "ヨ", "ウ", "ウォ", "ウェ", "ウィ", "ユ", "ウ", "ウィ", "イ"]
# カ行/タ行/ハ行は母音別に字形を変える
_HG_ROW = {
    "カ": ["カ", "キ", "ク", "ケ", "コ", "キャ", "キュ", "キョ"],
    "タ": ["タ", "チ", "ツ", "テ", "ト", "チャ", "チュ", "チョ"],
    "ハ": ["ハ", "ヒ", "フ", "ヘ", "ホ", "ヒャ", "ヒュ", "ヒョ"],
    "ナ": ["ナ", "ニ", "ヌ", "ネ", "ノ", "ニャ", "ニュ", "ニョ"],
    "マ": ["マ", "ミ", "ム", "メ", "モ", "ミャ", "ミュ", "ミョ"],
    "ラ": ["ラ", "リ", "ル", "レ", "ロ", "リャ", "リュ", "リョ"],
    "サ": ["サ", "シ", "ス", "セ", "ソ", "シャ", "シュ", "ショ"],
    "ア": ["ア", "イ", "ウ", "エ", "オ", "ヤ", "ユ", "ヨ"],
}
_HG_VOW_IDX = {"ㅏ": 0, "ㅓ": 0, "ㅗ": 0, "ㅐ": 1, "ㅔ": 1, "ㅣ": 1, "ㅚ": 1, "ㅟ": 1, "ㅡ": 2,
               "ㅜ": 2, "ㅘ": 3, "ㅝ": 3, "ㅚ2": 3, "ㅙ": 3, "ㅞ": 3, "ㅢ": 1,
               "ㅑ": 5, "ㅕ": 5, "ㅛ": 5, "ㅠ": 6, "ㅒ": 5, "ㅖ": 5}
_HG_VOW_SPECIAL = {"ㅘ": "ワ", "ㅙ": "ウェ", "ㅚ": "ウェ", "ㅝ": "ウォ", "ㅞ": "ウェ", "ㅟ": "ウィ", "ㅢ": "イ", "ㅒ": "イェ", "ㅖ": "イェ"}
_HG_FINAL = {1: "ク", 2: "ク", 3: "ク", 4: "ン", 5: "ン", 6: "ン", 7: "ン", 8: "ル", 9: "ル", 10: "ル", 11: "ル",
             12: "ル", 13: "ル", 14: "ル", 15: "ル", 16: "ム", 17: "プ", 18: "プ", 19: "ツ", 20: "ツ", 21: "ン", 22: "ツ",
             23: "ツ", 24: "ツ", 25: "ツ", 26: "ツ", 27: "ツ"}


def _hangul_syllable_to_kana(ch: str) -> str:
    code = ord(ch) - 0xAC00
    if code < 0 or code >= 11172:
        return ch
    ini = code // 588
    vow = (code % 588) // 28
    fin = code % 28
    ini_ch = _HG_INIT[ini]
    vow_ch = _HG_VOW[vow]
    special = _HG_VOW_SPECIAL.get(vow_ch)
    if special and ini_ch in ("ㅇ", "ㄱ", "ㅋ", "ㄷ", "ㅌ", "ㅂ", "ㅍ", "ㅎ"):
        if ini_ch == "ㅇ":
            base = special
        elif ini_ch in ("ㄱ", "ㅋ"):
            base = {"ワ": "クヮ", "ウェ": "クェ", "ウィ": "クィ", "ウォ": "クォ"}.get(special, special)
        elif ini_ch in ("ㄷ", "ㅌ"):
            base = special
        elif ini_ch in ("ㅂ", "ㅍ"):
            base = {"ワ": "パ", "ウェ": "ペ", "ウィ": "ピ", "ウォ": "ポ"}.get(special, special)
        else:
            base = special
        return base + _HG_FINAL.get(fin, "")
    if ini_ch == "ㅇ":
        base = _HG_KANA_VOW[vow]
        if fin:
            base += _HG_FINAL.get(fin, "")
        return base
    # ㄲ/ㄸ/ㅃ/ㅆ/ㅉ → ッ + 기본
    doubled = ini_ch in ("ㄲ", "ㄸ", "ㅃ", "ㅆ", "ㅉ")
    plain = {"ㄲ": "ㄱ", "ㄸ": "ㄷ", "ㅃ": "ㅂ", "ㅆ": "ㅅ", "ㅉ": "ㅈ"}.get(ini_ch, ini_ch)
    row = {"ㄱ": "カ", "ㅋ": "カ", "ㄴ": "ナ", "ㄷ": "タ", "ㅌ": "タ", "ㄹ": "ラ", "ㅁ": "マ", "ㅂ": "ハ", "ㅍ": "ハ",
           "ㅅ": "サ", "ㅈ": "タ", "ㅊ": "タ", "ㅎ": "ハ"}.get(plain, "ア")
    idx = _HG_VOW_IDX.get(vow_ch, 0)
    if plain in ("ㅈ", "ㅊ"):
        jmap = {"ㅏ": "チャ", "ㅐ": "チェ", "ㅑ": "チャ", "ㅓ": "チョ", "ㅔ": "チェ", "ㅕ": "チョ",
                "ㅗ": "チョ", "ㅛ": "チョ", "ㅜ": "チュ", "ㅠ": "チュ", "ㅡ": "チュ", "ㅣ": "チ", "ㅢ": "チ",
                "ㅘ": "チャ", "ㅝ": "チョ", "ㅟ": "チ", "ㅚ": "チェ", "ㅙ": "チェ", "ㅞ": "チェ", "ㅒ": "チェ", "ㅖ": "チェ"}
        base = jmap.get(vow_ch, "チャ")
        if vow_ch in ("ㅘ", "ㅝ"):
            base = ("チャ" if vow_ch == "ㅘ" else "チョ")
        return ("ッ" if doubled else "") + base + _HG_FINAL.get(fin, "")
    syl = _HG_ROW[row][min(idx, 7)]
    if doubled:
        syl = "ッ" + syl
    # カ行 ㅔ/ㅐ → ケ, ハ行 ㅔ/ㅐ → ヘ
    if vow_ch in ("ㅐ", "ㅔ"):
        syl = {"カ": "ケ", "タ": "テ", "ハ": "ヘ", "ナ": "ネ", "マ": "メ", "ラ": "レ", "サ": "セ", "ア": "エ"}.get(row, syl)
    if fin:
        syl += _HG_FINAL.get(fin, "")
    return syl


_HANGUL_PHRASE = {"진짜": "チンチャ"}


def hangul_to_kana(text: str) -> str:
    """한글 음절(일본어 원문에 섞인 예외 표기)을 가타카나 발음으로 옮긴다."""
    t = str(text or "")
    for ko, ja in _HANGUL_PHRASE.items():
        if ko in t:
            t = t.replace(ko, ja)
    return "".join(_hangul_syllable_to_kana(ch) if 0xAC00 <= ord(ch) <= 0xD7A3 else ch for ch in t)


def _pair(value, field=None, ja=None):
    """표시 문자열 → (KO 표시, JA 표시).

    - 원문이 일본어(자동 수집 데이터)면: KO는 한국어 음역, JA는 원문 그대로.
    - 원문이 한국어(수동 일정)면: JA는 번역표 값, KO는 원문(일본어 토큰만 음역).
    - 자동 수집 원문 제목 자체에 한글이 섞인 예외(예: 'なんキニ！ 진짜開心アジアツアー')는
      원본 데이터를 건드리지 않고 JA 표시 레이어에서만 가나로 옮긴다.
    """
    v = "" if value is None else str(value)
    if not v.strip():
        return "", ""
    # 내부 표식 '!_' (복수 회장·미정 회장 표기: '!_東京都内各所 (サーキットイベント等)')는 화면에 내보내지 않는다(2026-12-31 QA).
    if field == "venue" and v.startswith("!_"):
        v = v[2:]
    j = ("" if ja is None else str(ja)).strip()
    if field == "venue" and j.startswith("!_"):
        j = j[2:]
    if not j and field:
        j = (load_event_i18n().get(field) or {}).get(v.strip(), "")
    if not j:
        j = _gen_ja(v) if has_ko(v) else v
    if has_ko(j):
        j = hangul_to_kana(j)
    ko = ja_to_ko(v)
    return ko, j


def _ev_ja(ev: dict, key: str):
    """이벤트에 직접 담긴 JA 표시 필드(artistJa·tourJa·venueJa·ticketNoteJa …) — 없으면 None."""
    v = ev.get(key)
    if v is None:
        return None
    v = str(v).strip()
    return v or None


def _lineup_pair(ev: dict, i: int, name: str):
    """출연진 i번째 이름의 (KO, JA). lineupJa 가 있으면 그 값을 쓴다."""
    jas = ev.get("lineupJa") or []
    ja = str(jas[i]).strip() if i < len(jas) and str(jas[i]).strip() else None
    return _pair(name, "artist", ja=ja)


def _search_text(ev: dict) -> str:
    """카드 data-search 값: 원본 검색어 + 일본어 부분의 한국어 음역(둘 다 매칭)."""
    base = str(ev.get("search") or "")
    if not base or not has_ja(base):
        return base
    extra = ja_to_ko(base)
    return base if extra == base else "%s %s" % (base, extra.lower())


def _pair_attrs(ko: str, ja: str) -> str:
    """data-ko/data-ja 속성 문자열 (이미 esc 된 값을 받는다)."""
    return 'data-ko="%s" data-ja="%s"' % (ko, ja)


def _html_attrs(ko_html: str, ja_html: str) -> str:
    return 'data-ko-html="%s" data-ja-html="%s"' % (esc(ko_html), esc(ja_html))


# --------------------------------------------------------------------------- rooms

def load_rooms(cfg: dict) -> list:
    """config/nook_listings.json → 내부 계산용 방 목록.

    공개 config 에는 호실 번호가 없다. 비공개 ics 시트의 calendar 열쇠(호실 번호)는
    ics 시트 URL 안의 공개 리스팅 ID로 load_blocked_ics 에서 찾는다. 출력에는 내보내지 않는다.
    """
    rooms = []
    seen = set()
    for r in cfg.get("rooms") or []:
        slug = r["slug"]
        if slug in seen:
            raise SourceError("duplicate room slug %r" % slug)
        seen.add(slug)
        extras = []
        for extra in r.get("extra_listings") or []:
            url = extra.get("rooms_url")
            if not url:
                raise SourceError("extra listing url missing for room %r" % slug)
            extras.append({
                "calendar": extra.get("calendar"),
                "listing_id": str(extra.get("listing_id") or _listing_id_from_url(url)),
                "url": url,
            })
        label = r["label"]
        rooms.append({
            "slug": slug,
            "label": label,
            "short": label.split(" · ")[0],
            "url": r["rooms_url"],
            "calendar": r.get("room"),
            "listing_id": str(r.get("listing_id") or _listing_id_from_url(r.get("rooms_url"))),
            "extras": extras,
        })
    if not rooms:
        raise SourceError("no rooms in config/nook_listings.json")
    return rooms


def _listing_id_from_url(url: str) -> str:
    m = re.search(r"/rooms/(\d+)", str(url or ""))
    return m.group(1) if m else ""


def public_room(room: dict) -> dict:
    return {"slug": room["slug"], "label": room["label"], "short": room["short"], "url": room["url"]}


# --------------------------------------------------------------------------- stay

def resolve_stay(ev: dict, today: datetime.date):
    """(checkin, checkout, nights, ended) 를 돌려준다.

    stay.mode == 'rolling' (장기 팝업, 1박 연동) 은 당일을 기준으로 체크인을 굴린다.
    일정이 끝난 뒤에는 마지막 날 1박으로 고정한다.
    """
    st = ev.get("stay") or {}
    start = datetime.date.fromisoformat(ev["start"])
    end = datetime.date.fromisoformat(ev["end"])
    if st.get("mode") == "rolling":
        ci = max(today, start)
        if ci > end:
            return end, end + datetime.timedelta(days=1), 1, True
        return ci, ci + datetime.timedelta(days=1), 1, False
    ci = datetime.date.fromisoformat(st["checkin"])
    co = datetime.date.fromisoformat(st["checkout"])
    nights = int(st.get("nights") or (co - ci).days)
    if nights <= 0 or (co - ci).days != nights:
        raise SourceError("stay dates inconsistent for event %r" % ev.get("id"))
    ended = end < today
    if not ended and start <= today <= end and ci < today:
        # 진행 중인 다일 공연(예: 12/26~12/28 페스) — 시작일이 지난 뒤에도 지난 체크인 날짜로
        # 숙소를 검색하지 않게 오늘로 당긴다. 남은 밤 기준으로 checkout·nights 를 다시 센다.
        ci = today
        if co <= ci:
            co = ci + datetime.timedelta(days=1)
        nights = (co - ci).days
    return ci, co, nights, ended


def nights_of(ci: datetime.date, co: datetime.date):
    return [ci + datetime.timedelta(days=i) for i in range((co - ci).days)]


def is_ended_event(ev: dict, today: datetime.date, now: datetime.datetime = None) -> bool:
    """종료된 공연인가 — **실제 종료 시각**(JST, oshiste_event_end)이 지났으면 True.

    2027-01-01 00:00 버그: 종료일(end)만 보면 12/31 18:00~27:30(1/1 03:30) 같은 자정 넘김 공연이
    자정과 함께 사라졌다. 이제 종료 시각(24시+ 표기·자정 롤오버·심야/새벽 시작 안전 종료)까지 유지한다.
    시각 단서가 없는 공연은 종료일 23:59:59 까지 = 기존 end < today 규칙과 같다.
    now 를 주면 실제 종료 시각과 비교하고, 없으면 종료일(date) 기준으로 판정한다.
    2027-01-01 P1 — main 의 공개 산출물 필터는 항상 now 를 넘긴다(날짜 단위가 아니라 종료 시각 단위).
    """
    if now is not None:
        return oshiste_event_end.ended_by_now(ev, now)
    return oshiste_event_end.ended_before_day(ev, today)


def drop_ended_events(events: list, today: datetime.date, now: datetime.datetime = None):
    """실제 종료 시각이 지난 공연을 공개 산출물에서 일괄 제외한다 → (kept, dropped_ended).

    원본 큐레이션(data/idol_events.json)·자동 수집 스냅샷은 건드리지 않고, 공개 JSON·HTML·랜딩을
    만들기 직전에만 뺀다. now 를 주면 종료 시각이 지난 공연을 그 동기화 시점에 바로 뺀다(날짜 단위 아님).
    """
    kept = []
    dropped = 0
    for ev in events:
        if is_ended_event(ev, today, now=now):
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


def _patched_view(ev: dict) -> dict:
    """원본 dict 는 건드리지 않고 공식 확인값(EVENT_FIELD_PATCHES)만 덮은 사본 — 날짜 필터 판정용."""
    if not isinstance(ev, dict):
        return ev
    patch = EVENT_FIELD_PATCHES.get(str(ev.get("id") or ""))
    if not patch:
        return ev
    view = dict(ev)
    view.update(patch)
    return view


# --------------------------------------------------------------------------- availability: ics

def _expand_spans(spans, lo: datetime.date, hi: datetime.date) -> set:
    """(start, end_exclusive) 목록을 [lo, hi] 안의 날짜 집합으로 펼친다."""
    out = set()
    last = hi + datetime.timedelta(days=1)
    for s, e in spans:
        a = max(s, lo)
        b = min(e, last)
        d = a
        while d < b:
            out.add(d)
            d += datetime.timedelta(days=1)
    return out


def load_blocked_ics(rooms: list, lo: datetime.date, hi: datetime.date) -> dict:
    """비공개 ics 시트 → 리스팅 iCal → 일자별 '예약 불가' 집합. {calendar_name: set(date)}."""
    sa_raw = (os.environ.get("GOOGLE_SA_JSON") or "").strip()
    if not sa_raw:
        raise SourceError("GOOGLE_SA_JSON is empty")
    try:
        sa_info = json.loads(sa_raw)
    except Exception:
        raise SourceError("GOOGLE_SA_JSON is not valid JSON")

    import sync_blog_calendar as nook  # 같은 scripts/ 폴더. cryptography 는 ics 모드에서만 필요.

    cfg = load_json(CONFIG_PATH)
    ics_sheet_id = (os.environ.get("ICS_SHEET_ID") or cfg.get("ics_sheet_id") or "").strip()
    ics_tab = cfg.get("ics_tab", "ics")
    if not ics_sheet_id:
        raise SourceError("ICS_SHEET_ID is empty")
    try:
        token = nook.get_token(sa_info, nook.SCOPE)
        ics_map = nook.load_ics_map(token, ics_sheet_id, ics_tab)
    except Exception as exc:
        raise SourceError("ics config read: %s" % type(exc).__name__)
    if not ics_map:
        raise SourceError("ics sheet has no rows")

    blocked = {}
    empties = []
    for room in rooms:
        base_cal = nook.resolve_calendar_name(ics_map, room.get("calendar"), room.get("listing_id"))
        if not ics_map.get(base_cal):
            raise SourceError("ics url missing for listing %s" % (room.get("listing_id") or base_cal))
        room["calendar"] = base_cal
        cals = [base_cal]
        for extra in room["extras"]:
            extra_cal = nook.resolve_calendar_name(ics_map, extra.get("calendar"), extra.get("listing_id"))
            if not ics_map.get(extra_cal):
                raise SourceError("ics url missing for listing %s" % (extra.get("listing_id") or extra_cal))
            extra["calendar"] = extra_cal
            cals.append(extra_cal)
        for cal in cals:
            url = ics_map.get(cal)
            if not url:
                raise SourceError("ics url missing for calendar %r" % cal)
            try:
                raw = nook.fetch_ics(url)
                spans = nook.parse_ics(raw)
            except Exception as exc:
                raise SourceError("ics fetch/parse failed %r: %s" % (cal, type(exc).__name__))
            if not spans:
                # 빈 캘린더는 정상일 수 있지만 장애로 비었을 수도 있다. 두 번 확인한 뒤에만 받아들인다.
                try:
                    again = nook.fetch_ics(url)
                    if nook.parse_ics(again):
                        raise SourceError("empty iCal changed between confirmations")
                except SourceError:
                    raise
                except Exception as exc:
                    raise SourceError("empty iCal confirmation failed %r: %s" % (cal, type(exc).__name__))
                empties.append(cal)
            blocked[cal] = _expand_spans(spans, lo, hi)
    return {"blocked": blocked, "empties": empties}


def free_rooms_ics(rooms: list, blocked: dict, ci, co, adults: int):
    """기본 리스팅이 모든 밤 비어 있으면 기본 링크, 아니면 보조 리스팅(예: 같은 방 두 번째 리스팅)으로."""
    nights = nights_of(ci, co)
    out = []
    for room in rooms:
        base = blocked[room["calendar"]]
        if all(n not in base for n in nights):
            out.append(_free_entry(room, room["url"], ci, co, adults))
            continue
        for extra in room["extras"]:
            if all(n not in blocked[extra["calendar"]] for n in nights):
                out.append(_free_entry(room, extra["url"], ci, co, adults))
                break
    return out


# --------------------------------------------------------------------------- availability: sheet csv

SHEET_CSV_URL = "https://docs.google.com/spreadsheets/d/%s/gviz/tq?tqx=out:csv&gid=0"


def load_sheet_codes(cfg: dict) -> dict:
    """공개 시트 'Nook 예약가능일' CSV → {slug: {date_iso: code}} (0 가능 / 1 불가 / 2 보조 리스팅만 가능)."""
    url = SHEET_CSV_URL % cfg["sheet_id"]
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8", "replace")
    except Exception as exc:
        raise SourceError("sheet csv fetch failed: %s" % type(exc).__name__)
    rows = list(csv.reader(io.StringIO(text)))
    if not rows or [c.strip().lower() for c in rows[0][:3]] != ["room", "date", "blocked"]:
        raise SourceError("unexpected sheet csv header")
    codes = {}
    for row in rows[1:]:
        if len(row) < 3:
            continue
        slug, day, val = row[0].strip(), row[1].strip(), row[2].strip()
        if not slug or not day:
            continue
        try:
            code = int(float(val))
        except ValueError:
            raise SourceError("bad blocked code in sheet csv")
        codes.setdefault(slug, {})[day] = code
    if not codes:
        raise SourceError("sheet csv is empty")
    return codes


def free_rooms_csv(rooms: list, codes: dict, ci, co, adults: int):
    """시트 코드 기준. 창 밖(어느 방이든 값이 없음)이면 None(=unknown).

    코드에는 '기본 리스팅이 막혔는지'만 있고 보조 리스팅의 그날 상태는 없다.
    그래서 한 숙박의 모든 밤이 0(기본 가능)일 때 기본 링크, 모든 밤이 2일 때만 보조 링크로 본다.
    """
    nights = [n.isoformat() for n in nights_of(ci, co)]
    out = []
    for room in rooms:
        table = codes.get(room["slug"]) or {}
        vals = [table.get(n) for n in nights]
        if any(v is None for v in vals):
            return None
        if all(v == 0 for v in vals):
            out.append(_free_entry(room, room["url"], ci, co, adults))
        elif room["extras"] and all(v == 2 for v in vals):
            out.append(_free_entry(room, room["extras"][0]["url"], ci, co, adults))
    return out


# --------------------------------------------------------------------------- urls

def room_booking_url(base_url: str, ci, co, adults: int) -> str:
    return "%s?check_in=%s&check_out=%s&adults=%d" % (base_url, ci.isoformat(), co.isoformat(), adults)


# Airbnb 숙소 검색 — 에어비앤비는 "이 지역에는 숙소가 없습니다"(0건)를 내는 좁은 검색어가 있다.
# 'Amerikamura Shinsaibashi Osaka Japan' 같은 동네·회장 조합이나 'Hatsudai--Tokyo--Japan' 같은
# 동네 이름 대신, 동네 → 구(Ward/City) → 도시 순으로 넓힌 지역만 쓴다.
# · 오사카: 아메무라·신사이바시·난바 → 중앙구(Chuo-Ward), 우메다 → 기타구(Kita-Ward), 그 밖 → 오사카시 전체
# · 도쿄·수도권: 시부야·신주쿠·도시마·다이토 등 구 단위, 요코하마·사이타마·치바 등 도시 단위
# · 원정지: 도시 단위(서울·부산 K-POP 포함). 'Japan'(일본 전역) 폴백 금지.
AIRBNB_HOSTS = {"ko": "www.airbnb.co.kr", "ja": "www.airbnb.jp"}
AIRBNB_CITY_QUERIES = {
    "tokyo": "Tokyo--Japan",
    "yokohama": "Yokohama--Kanagawa--Japan",
    "kawasaki": "Kawasaki--Kanagawa--Japan",
    "saitama": "Saitama--Japan",
    "chiba": "Chiba--Japan",
    "kobe": "Kobe--Hyogo--Japan",
    "nagoya": "Nagoya--Aichi--Japan",
    "aichi": "Nagoya--Aichi--Japan",
    "fukuoka": "Fukuoka--Japan",
    "sapporo": "Sapporo--Hokkaido--Japan",
    "kyoto": "Kyoto--Japan",
    "okinawa": "Okinawa--Japan",
    "sendai": "Sendai--Miyagi--Japan",
    "miyagi": "Sendai--Miyagi--Japan",
    "takamatsu": "Takamatsu--Kagawa--Japan",
    "shizuoka": "Shizuoka--Japan",
    "oita": "Oita--Japan",
    "kanazawa": "Kanazawa--Ishikawa--Japan",
    "seoul": "Seoul--South-Korea",
    "busan": "Busan--South-Korea",
}
AIRBNB_OSAKA_CITY = "Osaka--Japan"
AIRBNB_TOKYO_CITY = "Tokyo--Japan"
# 오사카 — 동네·회장 키워드 → 구(Ward). 어디에도 안 맞으면 오사카시 전체(Osaka--Japan).
AIRBNB_OSAKA_WARD_RULES = (
    # 기타구: 우메다·중津·茶屋町·스카이빌딩·HEP FIVE·그랜드큐브/국제회의장·페스티벌홀(中之島)
    (re.compile(r"梅田|우메다|umeda|中津|なかつ|茶屋町|ちゃやまち|スカイビル|sky\s*building|hep\s*five|"
                r"グランフロント|grand\s*front|グランキューブ|大阪国際会議場|フェスティバルホール|"
                r"festival\s*hall|中之島|nakanoshima|北区|kita[\s-]*ward", re.I), "Kita-Ward--Osaka--Japan"),
    # 중앙구: 아메무라·신사이바시·난바·오사카성
    (re.compile(r"アメ村|アメリカ村|amerikamura|あめむら|心斎橋|신사이바시|shinsaibashi|難波|なんば|난바|"
                r"namba|中央区|chuo(?:\s*ward)?|大阪城|osaka[\s-]*jo|오사카성|오사카조", re.I),
     "Chuo-Ward--Osaka--Japan"),
    # 니시구: 기타호리에·홀리에·교세라돔
    (re.compile(r"北堀江|기타호리에|kitahorie|堀江|호리에|horie|京セラドーム|kyocera\s*dome|西区|nishi(?:\s*ward)?",
                re.I), "Nishi-Ward--Osaka--Japan"),
)
# 수도권(tokyo region — 도쿄 23구·요코하마·가와사키·사이타마·치바) — 구/도시 단위.
AIRBNB_KANTO_RULES = (
    (re.compile(r"横浜|요코하마|yokohama|みなとみらい|minato\s*mirai|ぴあアリーナ|kアリーナ|kt\s*zepp|"
                r"パシフィコ|赤レンガ|日産スタジアム|nissan\s*stadium|新横浜|shin[\s-]*yokohama", re.I),
     "Yokohama--Kanagawa--Japan"),
    (re.compile(r"川崎|가와사키|kawasaki|東扇島|higashi[\s-]*ogishima", re.I), "Kawasaki--Kanagawa--Japan"),
    (re.compile(r"所沢|tokorozawa|ベルーナドーム|belluna", re.I), "Tokorozawa--Saitama--Japan"),
    (re.compile(r"さいたま|사이타마|saitama|大宮|gmoアリーナ|gmo\s*arena", re.I), "Saitama--Japan"),
    (re.compile(r"船橋|funabashi|ららアリーナ|la\s*la\s*arena", re.I), "Funabashi--Chiba--Japan"),
    (re.compile(r"幕張|마쿠하리|makuhari|千葉|치바|chiba|zozo|蘇我|soga", re.I), "Chiba--Japan"),
    # 분쿄구(도쿄돔시티) — '東京ドームシティ'가 고토구 규칙에 먹히지 않게 고토구보다 먼저
    (re.compile(r"東京ドーム|도쿄돔|tokyo\s*dome|後楽園|고라쿠엔|korakuen|水道橋|스이도바시|suidobashi|"
                r"文京|분쿄|bunkyo", re.I), "Bunkyo--Tokyo--Japan"),
    # 시부야구: 시부야·하라주쿠·요요기·에비스·다이칸야마·하쓰다이·오모테산도
    (re.compile(r"渋谷|시부야|shibuya|原宿|하라주쿠|harajuku|代々木|요요기|yoyogi|恵比寿|에비스|ebisu|"
                r"代官山|다이칸야마|daikanyama|初台|하쓰다이|hatsudai|表参道|오모테산도|omotesando|"
                r"道玄坂|dogenzaka|deseo|o-east|o-west|spotify", re.I), "Shibuya--Tokyo--Japan"),
    # 신주쿠구: 신주쿠·다카다노바바·오쿠보·국립경기장(가스미가오카)
    (re.compile(r"新宿|신주쿠|shinjuku|高田馬場|타카다노바바|takadanobaba|大久保|오쿠보|okubo|"
                r"新大久保|歌舞伎町|kabukicho|国立競技場|국립경기장|mufgスタジアム|mufg\s*stadium|"
                r"japan\s*national\s*stadium|national\s*stadium", re.I), "Shinjuku--Tokyo--Japan"),
    # 도시마구(풀 시티 이름): 이케부쿠로·오츠카
    (re.compile(r"池袋|이케부쿠로|ikebukuro|大塚|오쓰카|오츠카|otsuka|巣鴨|스가모|sugamo|目白|메지로|"
                r"도시마|toshima", re.I), "Toshima-City--Tokyo--Japan"),
    # 다이토구: 아키하바라·아사쿠사·우에노
    (re.compile(r"秋葉原|아키하바라|akihabara|神田和泉町|aoharium|浅草|아사쿠사|asakusa|上野|우에노|ueno|"
                r"御徒町|오카치마치|타이토|taito", re.I), "Taito--Tokyo--Japan"),
    # 미나토구: 롯폰기·아카사카·신바시
    (re.compile(r"六本木|롯폰기|roppongi|exシアター|ex\s*theater|赤坂|아카사카|akasaka|新橋|신바시|shinbashi|"
                r"浜松町|하마마쓰초|hamamatsucho|白金高輪|시로카네다카나와|shirokane|高輪|takanawa|미나토|minato", re.I), "Minato--Tokyo--Japan"),
    # 고토구: 아리아케·도요스·오다이바·다이버시티
    (re.compile(r"有明|아리아케|ariake|豊洲|도요스|toyosu|ダイバーシティ|divercity|お台場|오다이바|odaiba|"
                r"toyota\s*arena|도요타\s*아레나|고토|koto", re.I), "Koto--Tokyo--Japan"),
    # 지요다구: 일본무도관·구단시타
    (re.compile(r"日本武道館|일본\s*무도관|武道館|budokan|九段下|구단시타|kudanshita|千代田|지요다|chiyoda", re.I),
     "Chiyoda--Tokyo--Japan"),
    # 스미다구: 료고쿠 국기관
    (re.compile(r"両国|료고쿠|ryogoku|国技館|국기관|kokugikan|墨田|스미다|sumida", re.I), "Sumida--Tokyo--Japan"),
    # 세타가야구: 시모키타자와
    (re.compile(r"下北沢|시모키타자와|shimokitazawa|三軒茶屋|世田谷|세타가야|setagaya", re.I), "Setagaya--Tokyo--Japan"),
    # 메구로구
    (re.compile(r"目黒|메구로|meguro", re.I), "Meguro--Tokyo--Japan"),
    # 무사시노시: 기치조지
    (re.compile(r"吉祥寺|키치조지|kichijoji|무사시노시|武蔵野市", re.I), "Musashino--Tokyo--Japan"),
    # 조후시: 게이오 아레나(구 '무사시노의 숲' 스포츠 플라자)
    (re.compile(r"京王アリーナ|게이오\s*아레나|keio\s*arena|武蔵野の森|무사시노노모리|musashino\s*forest|"
                r"調布|조후|chofu", re.I), "Chofu--Tokyo--Japan"),
)
# 그 밖의 원정지(나고야·후쿠오카·삿포로·센다이·오키나와·교토·가나자와 등) — 도시 단위.
AIRBNB_OTHER_CITY_RULES = (
    (re.compile(r"名古屋|나고야|nagoya|金山|kanayama|アスナル|バンテリン|矢場町|新栄|今池|栄エリア|사카에|"
                r"sound space deep|theater\s*zone|シアター\s*zone|fj\s*theatre|reny\s*limited|jammin|"
                r"japmin|クロコ|日本ガイシ|igアリーナ|ig\s*arena|aichi|아이치|愛知", re.I),
     "Nagoya--Aichi--Japan"),
    (re.compile(r"福岡|후쿠오카|fukuoka|博多|hakata|天神|tenjin|paypay|スカラエスパシオ|masurao|みずほ|"
                r"マリンメッセ|marine\s*messe|ももち|모모치", re.I), "Fukuoka--Japan"),
    (re.compile(r"札幌|삿포로|sapporo|プレミストドーム", re.I), "Sapporo--Hokkaido--Japan"),
    (re.compile(r"仙台|센다이|sendai|宮城|미야기|miyagi|みちのく|미치노쿠", re.I), "Sendai--Miyagi--Japan"),
    (re.compile(r"沖縄|오키나와|okinawa|宜野湾|기노완|ginowan", re.I), "Okinawa--Japan"),
    (re.compile(r"京都|교토|kyoto|ロームシアター|롬\s*시어터", re.I), "Kyoto--Japan"),
    (re.compile(r"高松|다카마쓰|takamatsu|香川", re.I), "Takamatsu--Kagawa--Japan"),
    (re.compile(r"静岡|시즈오카|shizuoka|ふもとっぱら|후모토파라", re.I), "Shizuoka--Japan"),
    (re.compile(r"大分|오이타|oita", re.I), "Oita--Japan"),
    (re.compile(r"金沢|가나자와|kanazawa|石川|이시카와|ishikawa", re.I), "Kanazawa--Ishikawa--Japan"),
)
AIRBNB_REGION_FALLBACKS = {
    "tokyo": AIRBNB_TOKYO_CITY,
    "kobe": "Kobe--Hyogo--Japan",
    "osaka": AIRBNB_OSAKA_CITY,
}
_AIRBNB_KOREA_BY_CITY = {"서울": "Seoul--South-Korea", "ソウル": "Seoul--South-Korea",
                         "seoul": "Seoul--South-Korea", "부산": "Busan--South-Korea",
                         "釜山": "Busan--South-Korea", "プサン": "Busan--South-Korea",
                         "busan": "Busan--South-Korea"}
_AIRBNB_OSAKA_RE = re.compile(r"osaka|namba|shinsaibashi|umeda|amerikamura|kyocera", re.I)
# 넓은 지역 필터 라벨 — 동네 힌트로 쓰지 않는다('도쿄·요코하마'가 요코하마로 오인되지 않게).
_AIRBNB_COARSE_LABELS = {"도쿄·요코하마", "오사카·도쿄", "우메다·신주쿠", "도쿄권", "전국", "오사카"}
# 오사카 난바 연계 포털 자동 수집이 예전에 붙이던 기본값 — 진짜 위치 힌트가 아니므로 빼고 본다.
_AIRBNB_LEGACY_DEFAULT = "Namba Osaka Japan"


def _airbnb_event_text(ev: dict) -> str:
    # region 필드는 넣지 않는다 — 지역이 'kobe'/'tokyo'처럼 넓을 때 회장 동네(尼崎·横浜 등)를 가리지 않게.
    bits = []
    for k in ("venue", "venueJa", "venueKo", "venueQuery", "city"):
        v = ev.get(k)
        if v:
            bits.append(str(v))
    lbl = str(ev.get("regionLabel") or "").strip()
    if lbl and lbl not in _AIRBNB_COARSE_LABELS:
        bits.append(lbl)
    # 기존 검색어도 힌트로 쓴다. 단, 오사카 밖 공연에 묻은 오사카 검색어와
    # 예전 기본값('Namba Osaka Japan')은 위치 힌트가 아니므로 뺀다.
    q = str(ev.get("searchQuery") or "").strip()
    region = str(ev.get("region") or "").strip().lower()
    if q and q != _AIRBNB_LEGACY_DEFAULT and (region == "osaka" or not _AIRBNB_OSAKA_RE.search(q)):
        bits.append(q)
    return " ".join(bits)


def airbnb_search_query(ev: dict) -> str:
    """공연 지역에 맞는 Airbnb 검색 지역 문자열(넓은 구·도시 단위).

    에어비앤비는 'Amerikamura Shinsaibashi Osaka Japan'·'Hatsudai--Tokyo--Japan'처럼
    동네·회장을 촘촘히 붙인 검색어에 "이 지역에는 숙소가 없습니다"(0건)를 내므로
    동네 → 구(Ward/City) → 도시 순으로 가장 가까운 넓은 지역을 고른다.

    - 오사카(nook 포함): 아메무라·신사이바시·난바 → Chuo-Ward, 우메다 → Kita-Ward,
      기타호리에·교세라돔 → Nishi-Ward, 그 밖 → Osaka--Japan.
    - 도쿄·수도권: 시부야·신주쿠·도시마(City)·다이토 등 구 단위, 요코하마 등 도시 단위.
    - 서울·부산 K-POP 은 각 도시 권역(Seoul--South-Korea / Busan--South-Korea).
    - 'Japan'(일본 전역)이나 오사카 밖 공연의 오사카 폴백은 쓰지 않는다.
    """
    region = str(ev.get("region") or "").strip().lower()
    city = str(ev.get("city") or "").strip().lower()
    if region == "korea" or city in ("seoul", "busan"):
        if city in ("seoul", "busan"):
            return AIRBNB_CITY_QUERIES[city]
        for lbl in ("regionLabel", "regionKo", "regionJa"):
            val = str(ev.get(lbl) or "").strip()
            if val in _AIRBNB_KOREA_BY_CITY:
                return _AIRBNB_KOREA_BY_CITY[val]
            if val.lower() in _AIRBNB_KOREA_BY_CITY:
                return _AIRBNB_KOREA_BY_CITY[val.lower()]
        text = _airbnb_event_text(ev)
        if re.search(r"busan|부산|釜山|プサン", text, re.I):
            return "Busan--South-Korea"
        return "Seoul--South-Korea"
    text = _airbnb_event_text(ev)
    if region == "osaka":
        for rx, query in AIRBNB_OSAKA_WARD_RULES:
            if rx.search(text):
                return query
        return AIRBNB_OSAKA_CITY
    if region == "tokyo":
        for rx, query in AIRBNB_KANTO_RULES:
            if rx.search(text):
                return query
        return AIRBNB_TOKYO_CITY
    if region == "kobe":
        if re.search(r"尼崎|아마가사키|amagasaki", text, re.I):
            return "Amagasaki--Hyogo--Japan"
        return "Kobe--Hyogo--Japan"
    if city and city in AIRBNB_CITY_QUERIES:
        return AIRBNB_CITY_QUERIES[city]
    for rx, query in AIRBNB_OTHER_CITY_RULES:
        if rx.search(text):
            return query
    lbl = str(ev.get("regionLabel") or "").strip()
    if lbl in _AIRBNB_KOREA_BY_CITY:
        return _AIRBNB_KOREA_BY_CITY[lbl]
    return AIRBNB_REGION_FALLBACKS.get(region, AIRBNB_TOKYO_CITY)


def search_url(query: str, ci, co, adults: int, lang: str = "ko") -> str:
    host = AIRBNB_HOSTS.get(lang, AIRBNB_HOSTS["ko"])
    return "https://%s/s/%s/homes?checkin=%s&checkout=%s&adults=%d" % (
        host, quote(query), ci.isoformat(), co.isoformat(), adults)


def airbnb_ja_url(url: str) -> str:
    """KO(airbnb.co.kr) 검색 URL → JA 모드(airbnb.jp) URL."""
    s = str(url or "")
    if s.startswith("https://www.airbnb.co.kr/"):
        return "https://www.airbnb.jp/" + s[len("https://www.airbnb.co.kr/"):]
    return s


def _free_entry(room: dict, base_url: str, ci, co, adults: int) -> dict:
    return {
        "slug": room["slug"],
        "label": room["label"],
        "short": room["short"],
        "bookingUrl": room_booking_url(base_url, ci, co, adults),
    }


# --------------------------------------------------------------------------- compute

def build_availability(events: list, rooms: list, source: str, avail, today: datetime.date) -> list:
    """공연별 빈방 상태. status: open | full | unknown | ended | na(난바 연계 아님)."""
    out = []
    for ev in events:
        ci, co, nights, ended = resolve_stay(ev, today)
        adults = int((ev.get("stay") or {}).get("adults") or 2)
        rec = {"id": ev["id"], "stay": {"checkin": ci.isoformat(), "checkout": co.isoformat(), "nights": nights}}
        eligible = bool(ev.get("nook")) and ev.get("region") == "osaka"
        if not eligible:
            rec["status"] = "na"
        elif ended:
            rec["status"] = "ended"
        else:
            if source == "ics":
                free = free_rooms_ics(rooms, avail["blocked"], ci, co, adults)
            else:
                free = free_rooms_csv(rooms, avail["codes"], ci, co, adults)
            if free is None:
                rec["status"] = "unknown"
            elif free:
                rec["status"] = "open"
            else:
                rec["status"] = "full"
            if free is not None:
                rec["freeCount"] = len(free)
                rec["freeRooms"] = free
                rec["bookingUrl"] = free[0]["bookingUrl"] if free else None
        rec["nearbySearchUrl"] = search_url(airbnb_search_query(ev), ci, co, adults)
        out.append(rec)
    return out


def build_availability_preserved(events: list, rooms: list, today: datetime.date, prev_doc: dict) -> list:
    """빈방 재계산 없이 직전 공개 JSON(data/idol_availability.json)의 빈방 상태를 보존한다.

    ics 자격증명(GOOGLE_SA_JSON)이 없는 수동 배포에서 csv 모드로 강등해 라이브
    빈방을 덮어쓰지 않도록 할 때 쓴다. 같은 이벤트 ID·같은 숙박 날짜면 직전
    기록을 그대로 쓰고, 새 이벤트·날짜가 바뀐 이벤트는 unknown(대상 외는 na/ended).
    """
    prev_by_id = {}
    for rec in (prev_doc.get("events") or []):
        if isinstance(rec, dict) and rec.get("id"):
            prev_by_id[rec["id"]] = rec
    out = []
    for ev in events:
        ci, co, nights, ended = resolve_stay(ev, today)
        adults = int((ev.get("stay") or {}).get("adults") or 2)
        eligible = bool(ev.get("nook")) and ev.get("region") == "osaka"
        stay = {"checkin": ci.isoformat(), "checkout": co.isoformat(), "nights": nights}
        old = prev_by_id.get(ev["id"])
        if (old and (old.get("stay") or {}).get("checkin") == stay["checkin"]
                and (old.get("stay") or {}).get("checkout") == stay["checkout"]
                and eligible):
            rec = dict(old)
            rec["id"] = ev["id"]
            rec["stay"] = stay
        else:
            # 직전 캐시가 있어도 이제 난바 연계 대상이 아니게 된 공연(예: region 오연결 교정)은 na 로 다시 매긴다.
            rec = {"id": ev["id"], "stay": stay}
            if not eligible:
                rec["status"] = "na"
            elif ended:
                rec["status"] = "ended"
            else:
                rec["status"] = "unknown"
        rec["nearbySearchUrl"] = search_url(airbnb_search_query(ev), ci, co, adults)
        out.append(rec)
    return out


def summarize(events: list, availability: list) -> dict:
    counts = {"events": len(events), "open": 0, "full": 0, "unknown": 0, "ended": 0, "na": 0}
    for rec in availability:
        counts[rec["status"]] += 1
    return counts


# --------------------------------------------------------------------------- livehouse auto

_TD_RE = re.compile(r'<td[^>]*\bdata-date="(\d{8})"[^>]*>(.*?)</td>', re.S)
_CAL_LINK_RE = re.compile(
    r'<a\b[^>]*href="([^"]*/schedule/detail/(\d+))"[^>]*class="([^"]*)"[^>]*>(.*?)</a>', re.S)


def _norm_name(text: str) -> str:
    """공연명 비교용: NFKC 소문자로 바꾸고 문자·숫자만 남긴다."""
    s = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "", s)


def month_list(today: datetime.date, last: datetime.date):
    y, m = today.year, today.month
    out = []
    while (y, m) <= (last.year, last.month):
        out.append((y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def fetch_livehouse_calendar(url: str, timeout: int = 20, expect_data_date: bool = True) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.getcode() != 200:
                raise SourceError("http %s" % resp.getcode())
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        # 월 페이지가 아직 없는 달(404)은 수집 건너뛰기로 처리한다.
        raise SourceError("http %s" % exc.code)
    if expect_data_date and "data-date" not in raw:
        raise SourceError("unexpected calendar page")
    return raw


def parse_livehouse_calendar(text: str, site: str) -> list:
    """월별 달력 HTML → [{site, date, title, detailUrl, detailId}]. night 이벤트는 뺀다."""
    out = []
    for td in _TD_RE.finditer(text):
        day = td.group(1)
        iso = "%s-%s-%s" % (day[:4], day[4:6], day[6:8])
        try:
            datetime.date.fromisoformat(iso)
        except ValueError:
            continue
        for link in _CAL_LINK_RE.finditer(td.group(2)):
            classes = link.group(3).split()
            if "schedule" not in classes or "night" in classes:
                continue
            title = html.unescape(re.sub(r"<[^>]+>", "", link.group(4)))
            title = re.sub(r"\s+", " ", title).strip()
            if not title:
                continue
            out.append({"site": site, "date": iso, "title": title,
                        "detailUrl": link.group(1), "detailId": link.group(2)})
    return out


# --------------------------------------------------------------------------- livehouse detail

_DET_ACT_RE = re.compile(r'<dl class="act">.*?<dd>(.*?)</dd>\s*</dl>', re.S)
_DET_TIME_RE = re.compile(r'<dl class="openTime">.*?<dd>(.*?)</dd>\s*</dl>', re.S)
_DET_PRICE_RE = re.compile(r'<dl class="price">.*?<dd>(.*?)</dd>\s*</dl>', re.S)
_DET_INFO_RE = re.compile(r'<div class="scheduleInfoArea">(.*?)<div class="scheduleArtistPh"', re.S)
_DET_LINK_RE = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)
_HHMM_RE = re.compile(r"(\d{1,2}):(\d{2})")

_TICKET_HOSTS = (
    ("tiget.net", "TIGET"),
    ("ticketdive.com", "TicketDive"),
    ("t-dv.com", "TicketDive"),
    ("livepocket.jp", "LivePocket"),
    ("eplus.jp", "e+"),
    ("l-tike.com", "ローチケ"),
    ("lawson", "ローチケ"),
)


def _clean_text(fragment: str) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))
    return re.sub(r"\s+", " ", s).strip()


def _hhmm(text):
    m = _HHMM_RE.search(text or "")
    return "%02d:%s" % (int(m.group(1)), m.group(2)) if m else ""


def _ticket_label(url: str) -> str:
    host = url.split("//", 1)[-1].split("/", 1)[0].lower()
    for key, label in _TICKET_HOSTS:
        if key in host:
            return label
    return "티켓"


def parse_livehouse_detail(text: str) -> dict:
    """라이브하우스 상세 페이지(clubdrop.jp / beyond-osaka.jp 공용 CMS) → 공연 상세 필드.

    [ACT] · [OPEN/START] · [料金] · 예약/티켓 링크만 뽑는다. 항목별로 실패하면 그 항목만
    빈 값으로 두고 예외를 밖으로 내지 않는다.
    """
    out = {"lineup": [], "openTime": "", "startTime": "", "timeText": "",
           "price": "", "ticketLinks": []}
    try:
        m = _DET_ACT_RE.search(text)
        if m:
            acts = [a.strip() for a in _clean_text(m.group(1)).split("/")]
            out["lineup"] = [a for a in acts if a and len(a) <= 60 and not is_placeholder_team_name(a)]
    except Exception:  # noqa: BLE001
        pass
    try:
        m = _DET_TIME_RE.search(text)
        if m:
            raw = _clean_text(m.group(1))
            if raw and raw.upper() not in ("TBA", "TBA/TBA") and _HHMM_RE.search(raw):
                pair = re.match(r"^(?:OPEN\s*)?(\d{1,2}:\d{2})\s*[/／]\s*(?:START\s*)?(\d{1,2}:\d{2})\b", raw, re.I)
                if pair:
                    out["openTime"] = _hhmm(pair.group(1))
                    out["startTime"] = _hhmm(pair.group(2))
                    rest = raw[pair.end():].strip(" ・·※")
                    if rest:
                        out["timeText"] = "OPEN %s / START %s %s" % (out["openTime"], out["startTime"], rest)
                else:
                    out["timeText"] = raw[:90]
    except Exception:  # noqa: BLE001
        pass
    try:
        m = _DET_PRICE_RE.search(text)
        if m:
            out["price"] = _clean_text(m.group(1))[:220]
    except Exception:  # noqa: BLE001
        pass
    try:
        m = _DET_INFO_RE.search(text)
        if m:
            seen = set()
            for lm in _DET_LINK_RE.finditer(m.group(1)):
                url = html.unescape(lm.group(1)).strip()
                if not url.startswith("http") or url in seen:
                    continue
                if re.search(r"\.(?:jpe?g|png|gif|webp)$", url, re.I):
                    continue
                low = url.lower()
                if any(d in low for d in ("clubdrop.jp", "beyond-osaka.jp", "bassontop",
                                          "twitter.com/beyond_osaka", "goith.jp", "osaka-varon",
                                          "osaka-zeela", "vijon.jp", "seata.jp", "zirco-tokyo",
                                          "otsukadeepa", "vampkin", "bangboo")):
                    continue
                seen.add(url)
                out["ticketLinks"].append({"label": _ticket_label(url), "url": url})
    except Exception:  # noqa: BLE001
        pass
    try:
        # 🛍️ 라이브하우스 공식 상세 본문에 실제로 적힌 물판·체키 가격만(티켓 가격 줄은 파서가 거른다).
        out["goodsPrices"] = goods_prices.extract_goods_from_html(text)
    except Exception:  # noqa: BLE001
        out["goodsPrices"] = []
    return out


def _decorate_from_detail(ev: dict, d: dict):
    """파싱 결과를 자동 수집 이벤트에 붙이고 표시용 time 문자열을 갱신한다."""
    # '詳細画像をご確認下さい。' 같은 안내문은 팀 이름이 아니다 — 출연 칩·팀 DB에 넣지 않는다.
    ev["lineup"] = [x for x in (d.get("lineup") or []) if str(x).strip() and not is_placeholder_team_name(x)]
    if isinstance(ev.get("lineupJa"), list):
        ev["lineupJa"] = [x for x in ev["lineupJa"] if str(x).strip() and not is_placeholder_team_name(str(x))]
    ev["openTime"] = d.get("openTime") or ""
    ev["startTime"] = d.get("startTime") or ""
    ev["timeText"] = d.get("timeText") or ""
    ev["price"] = d.get("price") or ""
    ev["ticketLinks"] = list(d.get("ticketLinks") or [])
    # pigoo JSON(AKIBAカルチャーズ劇場)의 予約期間 — 판매 일정·마감을 그대로 옮긴다.
    for k in ("ticketSales", "saleEnd", "walkIn", "walkInNoteJa", "walkInNoteKo"):
        if d.get(k):
            ev[k] = d[k]
    ev["goodsPrices"] = goods_prices.merge_goods(d.get("goodsPrices"), [],
                                                 source_url=str(ev.get("detailUrl") or ""))
    if ev["openTime"] and ev["startTime"]:
        ev["time"] = "OPEN %s / START %s" % (ev["openTime"], ev["startTime"])
    elif ev["timeText"]:
        ev["time"] = ev["timeText"]
    ev["detailParsed"] = True
    if ev["lineup"]:
        ev["search"] = ("%s %s" % (ev.get("search") or "", " ".join(ev["lineup"]))).strip().lower()


_DETAIL_FIELDS = ("lineup", "openTime", "startTime", "timeText", "price", "ticketLinks",
                  "detailParsed", "time", "search", "goodsPrices")


def fetch_livehouse_detail(url: str, timeout: int = 20) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.getcode() != 200:
            raise SourceError("http %s" % resp.getcode())
        raw = resp.read().decode("utf-8", "replace")
    return parse_livehouse_detail(raw)


# --------------------------------------------------------------------------- 도쿄 라이브하우스 파서 (2026-12-27)
# 오사카 Bass On Top CMS(6곳)와 다른 CMS 4종의 월별 스케줄 파서.
# - bassontop(新宿Zirco Tokyo) = 오사카 6곳과 같은 parse_livehouse_calendar/parse_livehouse_detail 그대로.
# - deseo(SHIBUYA DESEO) = 월 페이지 안에 출연진·시간·가격·티켓 링크까지 있어 개별 상세 요청 없음(detail_mode=month).
# - creato(恵比寿CreAto · 白金高輪SELENE b2) = 같은 CMS: 월 캘린더 ul#dayTile + 상세 events/index.html?r=NNNN.
# - revoice(池袋リヴォイス) = 월별 목록 + 상세 post-NN(출연·개장/개연·料金·INFO).

_PLACEHOLDER_TITLE_RE = re.compile(
    r"^\s*[【\[]?\s*(?:HALL\s*RENTAL|PRIVATE\s*(?:RENTAL|PARTY|EVENT)|RENTAL\s*EVENT|"
    r"ホール\s*レンタル|貸切(?:り)?|休館|メンテナンス|点検|OFF(?![A-Za-z]))", re.I)

# 2027-01-01 신뢰도 수리 — 휴업·휴관·운영 안내문만 골라내는 제목 패턴(재발 방지 가드).
#  · 사고: SHIBUYA DESEO 월간 스케줄의 <span class="title"> 에 적힌 휴업 공지
#    「1月1日～3日までは休業とさせていただき、4日から通常通り営業いたします。」가 공연 제목으로 수집돼
#    1/1~1/3 카드 3장이 '시간 미확정'으로 공개됐다.
#  · 실제 공연 제목 오탐 금지: '営業'·'お知らせ'·'休み' 같은 낱말만으로는 거르지 않는다
#    (예: 「…リリースイベント開催決定のお知らせ！」 는 진짜 공연 — 지금 데이터에 실재).
#    휴업·휴관 안내문에서만 쓰이는 표현만 잡는다.
_NOTICE_TITLE_RE = re.compile(
    r"(?:休業|休館|営業いたし|営業致し|通常(?:通り|どおり)営業|メンテナンス|ホール\s*レンタル|"
    r"貸切のみ|貸切営業|貸し切り営業)", re.I)


def is_notice_event_title(title) -> bool:
    """휴업·휴관·운영 안내문 제목인가 — 공연이 아니라 공지문이면 True."""
    return bool(_NOTICE_TITLE_RE.search(str(title or "")))


def _split_names(fragment: str) -> list:
    """출연진 조각(HTML · <br> · '/' 구분) → 이름 목록. 60자 넘는 문장은 뺀다."""
    s = re.sub(r"<br\s*/?>", "\n", fragment or "", flags=re.I)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    out = []
    for part in re.split(r"[\n/／]+", s):
        nm = re.sub(r"\s+", " ", part).strip(" ・·")
        if nm and 1 < len(nm) <= 60 and nm not in out and nm not in ("出演", "出演者"):
            out.append(nm)
    return out


def _livehouse_ticket_links(fragment: str) -> list:
    """상세 조각의 외부 티켓 링크 → [{label, url}]. SNS·자체 도메인·이미지는 뺀다."""
    out, seen = [], set()
    for href in re.findall(r'href="(https?://[^"]+)"', fragment or ""):
        url = html.unescape(href).strip()
        if not url or url in seen:
            continue
        low = url.lower()
        if re.search(r"\.(?:jpe?g|png|gif|webp|pdf)$", low):
            continue
        if any(d in low for d in ("twitter.com", "//x.com/", "instagram.com", "youtube.com", "facebook.com",
                                  "deseo.co.jp", "creato.bz", "selene.studio", "re-voice.tokyo", "zirco-tokyo.jp")):
            continue
        seen.add(url)
        out.append({"label": _ticket_label(url), "url": url})
    return out


def _midnight_start(open_t: str, start_t: str) -> str:
    """'OPEN 23:30 / START 0:00' 처럼 자정을 넘긴 시작 시각 → '24:00'(날짜는 공연 시작일 그대로)."""
    if start_t and start_t[:2] == "00" and open_t and int(open_t[:2]) >= 22:
        return "24:%s" % start_t[3:]
    return start_t


# --- SHIBUYA DESEO (deseo.co.jp/schedule/YYYY-MM) ---
_DESEO_ARTICLE_RE = re.compile(r'<article class="schedule-box">(.*?)</article>', re.S)
_DESEO_HEAD_RE = re.compile(r"<h3>\s*(\d{1,2})/(\d{1,2})")
_DESEO_TITLE_RE = re.compile(r'<span class="title">(.*?)</span>', re.S)
_DESEO_TIME_RE = re.compile(r"Open\s*/\s*Start\s*[:：]\s*(\d{1,2}:\d{2})\s*[/／]\s*(\d{1,2}:\d{2})", re.I)


def parse_deseo_month(text: str, y: int, m: int, site: str = "deseo", month_url: str = "") -> list:
    """SHIBUYA DESEO 월별 스케줄(article.schedule-box 1건 = 1공연) → entries(detail 포함)."""
    src = text or ""
    hm2 = re.search(r"<h2>\s*(\d{4})\.(\d{1,2})\s+Live Schedule", src)
    if hm2 and (int(hm2.group(1)) != y or int(hm2.group(2)) != m):
        return []  # 페이지 머리글이 요청한 달과 다르면 받지 않는다
    out = []
    for blk in _DESEO_ARTICLE_RE.findall(src):
        try:
            hm = _DESEO_HEAD_RE.search(blk)
            tm = _DESEO_TITLE_RE.search(blk)
            if not hm or not tm:
                continue
            # 헤더는 '12/1(TUE)' = 월/일 — 월이 다르면 이 달 공연이 아니다.
            if int(hm.group(1)) != m:
                continue
            day = datetime.date(y, m, int(hm.group(2)))
            title = _clean_text(tm.group(1))
            if not title or _PLACEHOLDER_TITLE_RE.search(title) or is_notice_event_title(title):
                continue  # 자리표시(HALL RENTAL 등)·휴업/휴관 안내문은 공연이 아니다
            h4_end = blk.find("</h4>")
            tail = blk[h4_end + 5:] if h4_end >= 0 else blk
            dm = re.search(r'<p class="schedule-detail">(.*?)</p>', tail, re.S)
            detail_html = dm.group(1) if dm else ""
            perf_html = tail.split('<p class="schedule-detail">', 1)[0]
            pm = re.search(r"<p[^>]*>(.*?)</p>", perf_html, re.S)
            lineup = _split_names(pm.group(1)) if pm else []
            det_text = html.unescape(re.sub(r"<br\s*/?>", "\n", detail_html, flags=re.I))
            det_text = re.sub(r"<[^>]+>", " ", det_text)
            det_lines = [re.sub(r"\s+", " ", x).strip() for x in det_text.split("\n")]
            open_t = start_t = price = ""
            tm2 = _DESEO_TIME_RE.search(re.sub(r"\s+", " ", det_text))
            if tm2:
                open_t = _hhmm(tm2.group(1))
                start_t = _midnight_start(open_t, _hhmm(tm2.group(2)))
            for line in det_lines:
                if re.match(r"^Ticket\s*[:：]", line, re.I):
                    price = re.sub(r"^Ticket\s*[:：]\s*", "", line).strip()[:220]
                    break
            try:
                goods = goods_prices.extract_goods_from_html(detail_html)
            except Exception:  # noqa: BLE001
                goods = []
            detail = {"lineup": lineup[:LINEUP_MAX], "openTime": open_t, "startTime": start_t, "timeText": "",
                      "price": price, "ticketLinks": _livehouse_ticket_links(detail_html), "goodsPrices": goods}
            # 개별 상세 페이지가 없어 제목·날짜로 고정 ID 을 만든다(실행할 때마다 같은 ID).
            digest = hashlib.sha1(("%s|%s" % (day.isoformat(), title)).encode("utf-8")).hexdigest()[:10]
            out.append({"site": site, "date": day.isoformat(), "title": title,
                        "detailUrl": month_url, "detailId": digest, "detail": detail})
        except Exception:  # noqa: BLE001
            continue
    return out


# --- 恵比寿CreAto · 白金高輪SELENE b2 (같은 CMS) ---
_CREATO_LI_RE = re.compile(r"<li([^>]*)>(.*?)</li>", re.S)
_CREATO_LINK_RE = re.compile(r'<a href="([^"]*events/index\.html\?r=(\d+))"[^>]*>(.*?)</a>', re.S)


def parse_creato_month(text: str, y: int, m: int, site: str = "creato", base_url: str = "") -> list:
    """CreAto·SELENE 월 캘린더(ul#dayTile) → entries. 출연진·시간·가격·티켓은 상세(r=NNNN)에서.

    이 CMS 는 지난달·이번 달·다음 달까지만 페이지를 열어 주고, 아직 없는 먼 달(?y=&m=)은
    200 으로 이번 달 페이지를 돌려준다(2026-12-27 실측: 2027-02 → 'December 2026').
    그래서 페이지 머리글의 달·연도가 요청한 달과 다르면 빈 목록으로 받는다.
    """
    src = text or ""
    hm = re.search(r'<dt class="ox_Month">(\d+)</dt>\s*<dd class="ox_Year">([^<]+)</dd>', src)
    if hm:
        ym = re.search(r"(\d{4})", hm.group(2))
        if int(hm.group(1)) != m or not ym or int(ym.group(1)) != y:
            return []
    i = src.find('id="dayTile"')
    if i < 0:
        return []
    j = src.find("</ul>", i)
    seg = src[i:j] if j > i else src[i:]
    out, seen = [], set()
    for attrs, body in _CREATO_LI_RE.findall(seg):
        if "exMonth" in attrs:
            continue
        dm = re.search(r'ox_Day">(\d+)<', body)
        if not dm:
            continue
        try:
            day = datetime.date(y, m, int(dm.group(1)))
        except ValueError:
            continue
        for href, rid, label in _CREATO_LINK_RE.findall(body):
            title = _clean_text(label)
            if not title or _PLACEHOLDER_TITLE_RE.search(title) or is_notice_event_title(title):
                continue  # 자리표시(HALL RENTAL 등)·휴업/휴관 안내문은 공연이 아니다
            if (day.isoformat(), rid) in seen:
                continue
            seen.add((day.isoformat(), rid))
            url = href if href.startswith("http") else (base_url.rstrip("/") + "/" + href.lstrip("/"))
            out.append({"site": site, "date": day.isoformat(), "title": title,
                        "detailUrl": url, "detailId": rid})
    return out


def parse_creato_detail(text: str) -> dict:
    """CreAto·SELENE 이벤트 상세 → lineup·open/start·price·ticketLinks."""
    out = {"lineup": [], "openTime": "", "startTime": "", "timeText": "", "price": "", "ticketLinks": []}
    src = text or ""
    try:
        m = re.search(r'<p class="performer">(.*?)</p>', src, re.S)
        if m:
            out["lineup"] = _split_names(m.group(1))[:LINEUP_MAX]
    except Exception:  # noqa: BLE001
        pass
    try:
        om = re.search(r'<p class="evOpen">(.*?)</p>', src, re.S)
        sm = re.search(r'<p class="evStart">(.*?)</p>', src, re.S)
        out["openTime"] = _hhmm(_clean_text(om.group(1))) if om else ""
        out["startTime"] = _midnight_start(out["openTime"], _hhmm(_clean_text(sm.group(1))) if sm else "")
        if not out["openTime"] and out["startTime"]:
            out["timeText"] = "START %s" % out["startTime"]
    except Exception:  # noqa: BLE001
        pass
    try:
        pm = re.search(r'<p class="tiketPrice">(.*?)</p>', src, re.S)
        if pm:
            price = _clean_text(pm.group(1))
            price = re.sub(r"\\\s*(?=\d)", "¥", price)  # 폰트 표기 '\6,000' → '¥6,000'
            out["price"] = price[:220]
    except Exception:  # noqa: BLE001
        pass
    try:
        tm = re.search(r'<p class="tiketInfo">(.*?)</p>', src, re.S)
        if tm:
            out["ticketLinks"] = _livehouse_ticket_links(tm.group(1))
    except Exception:  # noqa: BLE001
        pass
    try:
        out["goodsPrices"] = goods_prices.extract_goods_from_html(src)
    except Exception:  # noqa: BLE001
        out["goodsPrices"] = []
    return out


# --- 池袋リヴォイス (re-voice.tokyo/schedule/month/YYYY-MM/) ---
_REVOICE_SPLIT = re.compile(r'(?=<div class="schedule-date-wrap">)')
_REVOICE_DATE_RE = re.compile(r'<time class="schedule-date[^"]*"\s+datetime="(\d{4}-\d{2}-\d{2})"')
_REVOICE_DT_RE = re.compile(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", re.S)
_REVOICE_POST_RE = re.compile(r"https?://re-voice\.tokyo/schedule/post-(\d+)/?")


def parse_revoice_month(text: str, y: int, m: int, site: str = "revoice") -> list:
    """池袋リヴォイス 월별 목록 → entries(목록의 OPEN/START·가격 포함). 출연진·티켓은 상세에서."""
    src = text or ""
    ym = re.search(r'<div class="schedule-ym">\s*<strong>\s*(\d{4})-(\d{2})\s*</strong>', src)
    if ym and (int(ym.group(1)) != y or int(ym.group(2)) != m):
        return []  # 페이지 머리글이 요청한 달과 다르면 받지 않는다
    out, seen = [], set()
    for blk in _REVOICE_SPLIT.split(src)[1:]:
        dm = _REVOICE_DATE_RE.search(blk)
        if not dm:
            continue
        iso = dm.group(1)
        if iso[:7] != "%04d-%02d" % (y, m):
            continue
        for dl in re.findall(r'<dl class="schedule-list">(.*?)</dl>', blk, re.S):
            for dt, dd in _REVOICE_DT_RE.findall(dl):
                try:
                    pm = _REVOICE_POST_RE.search(dt)
                    tm = re.search(r'<a[^>]*href="[^"]*post-\d+/?"[^>]*>(.*?)</a>', dd, re.S)
                    title = _clean_text(tm.group(1)) if tm else ""
                    if not pm or not title or _PLACEHOLDER_TITLE_RE.search(title):
                        continue
                    pid = pm.group(1)
                    if pid in seen:
                        continue
                    seen.add(pid)
                    open_t = start_t = price = ""
                    for p in re.findall(r"<p>(.*?)</p>", dd, re.S):
                        ptxt = _clean_text(re.sub(r"<br\s*/?>", " ", p, flags=re.I))
                        om = re.match(r"OPEN\s+(\d{1,2}:\d{2})\s*/\s*START\s+(\d{1,2}:\d{2})", ptxt, re.I)
                        if om and not open_t:
                            open_t = _hhmm(om.group(1))
                            start_t = _midnight_start(open_t, _hhmm(om.group(2)))
                            continue
                        if not price and ("料金" in ptxt or re.search(r"[¥￥]|円", ptxt)):
                            price = re.sub(r"^チケット料金\s*", "", ptxt).strip()[:220]
                    detail = {"lineup": [], "openTime": open_t, "startTime": start_t, "timeText": "",
                              "price": price, "ticketLinks": [], "goodsPrices": []}
                    out.append({"site": site, "date": iso, "title": title,
                                "detailUrl": "https://re-voice.tokyo/schedule/post-%s/" % pid,
                                "detailId": pid, "detail": detail})
                except Exception:  # noqa: BLE001
                    continue
    return out


def parse_revoice_detail(text: str) -> dict:
    """池袋リヴォイス 상세 → 出演·開場/開演·チケット料金·INFO 링크."""
    out = {"lineup": [], "openTime": "", "startTime": "", "timeText": "", "price": "", "ticketLinks": []}
    src = text or ""
    try:
        dl = re.search(r'<dl class="schedule-single-list">(.*?)</dl>', src, re.S)
        if dl:
            for label, val in re.findall(r"<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", dl.group(1), re.S):
                key = _clean_text(label).replace(" ", "")
                if key in ("出演", "出演者"):
                    out["lineup"] = _split_names(val)[:LINEUP_MAX]
                elif "開場" in key and "開演" in key:
                    v = _clean_text(re.sub(r"<br\s*/?>", " ", val, flags=re.I))
                    hm = re.match(r"\s*(\d{1,2}:\d{2})\s*[/／]\s*(\d{1,2}:\d{2})", v)
                    if hm:
                        out["openTime"] = _hhmm(hm.group(1))
                        out["startTime"] = _midnight_start(out["openTime"], _hhmm(hm.group(2)))
                elif "料金" in key:
                    out["price"] = _clean_text(re.sub(r"<br\s*/?>", " ", val, flags=re.I))[:220]
                elif "INFO" in key.upper():
                    out["ticketLinks"] = _livehouse_ticket_links(val)
        if not out["openTime"] and out["startTime"]:
            out["timeText"] = "START %s" % out["startTime"]
    except Exception:  # noqa: BLE001
        pass
    try:
        out["goodsPrices"] = goods_prices.extract_goods_from_html(src)
    except Exception:  # noqa: BLE001
        out["goodsPrices"] = []
    return out


# --- LD&K WordPress (下北沢シャングリラ · 渋谷Star Lounge) · 大塚Hearts Next / + · omatsuri (新宿MARZ · GRIT · GOODMAN) · pigoo JSON (AKIBAカルチャーズ劇場) ---
# 2026-12-27 도쿄 2차 대확장 — A급 11곳. 모두 목록·API 안에 출연진·시간·가격·티켓 링크가 있어
# 개별 상세 요청 없이(detail_mode="month") 월 페이지/목록 파싱만으로 카드를 채운다.
_LDK_POST_SPLIT = re.compile(r'(?=<div id="post-\d+")')
_LDK_TITLE_DATE_RE = re.compile(r'<h2 class="post-title">\s*(?:<[^>]+>\s*)?(\d{1,2})/(\d{1,2})')
_LDK_OPEN_RE = re.compile(
    r"OPEN\s*(\d{1,2})\s*[:：]?\s*(\d{2})\s*[/／]\s*START\s*(\d{1,2})\s*[:：]?\s*(\d{2})", re.I)
_LDK_STRONG_RE = re.compile(r"<strong[^>]*>(.*?)</strong>", re.S)
_LDK_PART_RE = re.compile(r"^【?\s*(?:\d+|前売|当日)\s*部?\s*】?$|^[【\[].{0,6}部.{0,6}[】\]]$")
_LDK_NEXT_RE = re.compile(r'<a[^>]+href="([^"]+)"[^>]*>\s*Next\b', re.I)
_LIVEHOUSE_TICKET_HOSTS = ("ticketdive.com", "t-dv.com", "tiget.net", "livepocket.jp", "eplus.jp",
                           "l-tike.com", "lawson", "zaiko.io", "bambooticket", "ticketbook",
                           "buzz-ticket.com", "ticketme.io", "linkticket", "peatix.com", "teket")
_PRICE_LINE_RE = re.compile(r"[¥￥]|円|ドリンク|前売|当日|料金|無料|adv|door", re.I)


def _livehouse_ticket_hosts_links(fragment: str) -> list:
    """조각 안의 티켓 도메인 URL(href 또는 본문 URL) → [{label, url}]."""
    out, seen = [], set()
    frag = fragment or ""
    for m in re.finditer(r'href="(https?://[^"]+)"', frag):
        url = html.unescape(m.group(1)).strip()
        low = url.lower()
        if any(h in low for h in _LIVEHOUSE_TICKET_HOSTS) and url not in seen:
            seen.add(url)
            out.append({"label": _ticket_label(url), "url": url})
    for m in re.finditer(r"https?://[^\s<>\"']+", re.sub(r"<[^>]+>", " ", frag)):
        url = html.unescape(m.group(0)).strip().rstrip("。、,.")
        low = url.lower()
        if any(h in low for h in _LIVEHOUSE_TICKET_HOSTS) and url not in seen:
            seen.add(url)
            out.append({"label": _ticket_label(url), "url": url})
    return out


def _ldk_next_page(text: str, cur_url: str) -> str:
    """LD&K 월 페이지의 'Next ›' 링크 → 다음 페이지 URL(없으면 '')."""
    m = _LDK_NEXT_RE.search(text or "")
    return html.unescape(m.group(1)) if m else ""


def parse_ldk_month(text: str, y: int, m: int, site: str = "ldk", month_url: str = "") -> list:
    """LD&K WordPress 월 페이지(div#post-N) → entries(detail 포함).

    포스트 하나 = 공연 하나. h2.post-title 이 '1/3(日)' 날짜, 첫 <strong> 이 공연명,
    나머지 줄이 출연진·OPEN/START·가격·티켓 링크다. 월 페이지는 10건씩 /page/N/ 로 이어진다.
    """
    out, seen = [], set()
    for blk in _LDK_POST_SPLIT.split(text or "")[1:]:
        try:
            dm = _LDK_TITLE_DATE_RE.search(blk)
            if not dm or int(dm.group(1)) != m:
                continue
            day = datetime.date(y, m, int(dm.group(2)))
            pm = re.search(r'<div id="post-(\d+)"', blk)
            pid = pm.group(1) if pm else hashlib.sha1(
                ("%s|%s" % (day.isoformat(), month_url)).encode("utf-8")).hexdigest()[:10]
            if pid in seen:
                continue
            seen.add(pid)
            ci = blk.find('<div class="post-content-content">')
            if ci < 0:
                continue
            content = blk[ci + len('<div class="post-content-content">'):]
            cut = content.find('<div class="clear">')
            if cut >= 0:
                content = content[:cut]
            strongs = _LDK_STRONG_RE.findall(content)
            title = _clean_text(" ".join(strongs)).strip() if strongs else ""
            body = _LDK_STRONG_RE.sub("\n", content)
            lines = []
            for part in re.split(r"<br\s*/?>|</p>|</div>", body, flags=re.I):
                t = _clean_text(part)
                if t:
                    lines.append(t)
            if not title:
                title = next((x for x in lines if x.strip()), "")
            if not title or _PLACEHOLDER_TITLE_RE.search(title) or is_notice_event_title(title):
                continue  # 자리표시(HALL RENTAL 등)·휴업/휴관 안내문은 공연이 아니다
            open_t = start_t = ""
            t_idx = -1
            for i, ln in enumerate(lines):
                om = _LDK_OPEN_RE.search(ln)
                if om:
                    open_t = "%02d:%s" % (int(om.group(1)), om.group(2))
                    start_t = _midnight_start(open_t, "%02d:%s" % (int(om.group(3)), om.group(4)))
                    t_idx = i
                    break
            tnorm = _norm_name(title)
            lineup = []
            if t_idx > 0:
                for ln in lines[:t_idx]:
                    if _LDK_PART_RE.match(ln) or _norm_name(ln) == tnorm:
                        continue
                    if ln in ("出演", "出演者") or ln in lineup:
                        continue
                    if 1 < len(ln) <= 60:
                        lineup.append(ln)
            price_bits = []
            tail_lines = lines[t_idx + 1:] if t_idx >= 0 else lines
            for ln in tail_lines:
                if _PRICE_LINE_RE.search(ln) and ln not in price_bits:
                    price_bits.append(ln)
            price = " / ".join(price_bits)[:220]
            try:
                goods = goods_prices.extract_goods_from_html(content)
            except Exception:  # noqa: BLE001
                goods = []
            detail = {"lineup": lineup[:LINEUP_MAX], "openTime": open_t, "startTime": start_t, "timeText": "",
                      "price": price, "ticketLinks": _livehouse_ticket_hosts_links(content),
                      "goodsPrices": goods}
            out.append({"site": site, "date": day.isoformat(), "title": title,
                        "detailUrl": month_url, "detailId": pid, "detail": detail})
        except Exception:  # noqa: BLE001
            continue
    return out


# --- 大塚Hearts Next / 大塚Hearts + (hearts-web.net, 같은 WordPress 테마) ---
_HEARTS_SPLIT = re.compile(r'(?=<div class="liveSpec"\s*>)')
_HEARTS_DAY_RE = re.compile(r'<p class="theDay">\s*(\d{1,2})')
_HEARTS_TITLE_RE = re.compile(r'<h4 class="theTitle">(.*?)</h4>', re.S)
_HEARTS_SUB_RE = re.compile(r'<p class="theSubTitle">(.*?)</p>', re.S)
_HEARTS_LI_RE = re.compile(r'<li>(.*?)</li>', re.S)
_HEARTS_URL_RE = re.compile(r'<a href="(https://hearts-web\.net/(?:next|plus)/live-schedule/[^"#]+)"')
_HEARTS_OPEN_RE = re.compile(r"open\s*(\d{1,2})[:：](\d{2})\s*/\s*start\s*(\d{1,2})[:：](\d{2})", re.I)


def _split_lineup_slashes(raw: str) -> list:
    """출연진 표기를 '/'·'／' 로 나누되 괄호 안의 '/' 는 나누지 않는다.

    2026-12-31 QA — 大塚Hearts Next 'ふぃるすふれっと (オリジナル ソロ / ユニット)' 가
    괄호 안 '/' 에서 갈려 'ユニット)' 정크 조각 행이 생기던 문제를 막는다.
    """
    out, buf, depth = [], [], 0
    for ch in str(raw or ""):
        if ch in "(（":
            depth += 1
        elif ch in ")）":
            depth = max(0, depth - 1)
        if depth == 0 and ch in "/／":
            out.append("".join(buf))
            buf = []
            continue
        buf.append(ch)
    out.append("".join(buf))
    return out


def parse_hearts_month(text: str, y: int, m: int, site: str = "heartsnext") -> list:
    """大塚Hearts Next/+ 월별 목록(div.liveSpec) → entries(detail 포함).

    월 헤더 <h3>2026.12</h3> 가 요청 월과 다르면 받지 않는다.
    """
    src = text or ""
    hm = re.search(r"<h3>\s*(\d{4})\.(\d{1,2})\s*</h3>", src)
    if hm and (int(hm.group(1)) != y or int(hm.group(2)) != m):
        return []
    out, seen = [], set()
    for blk in _HEARTS_SPLIT.split(src)[1:]:
        try:
            dm = _HEARTS_DAY_RE.search(blk)
            tm = _HEARTS_TITLE_RE.search(blk)
            if not dm or not tm:
                continue
            day = datetime.date(y, m, int(dm.group(1)))
            title = _clean_text(tm.group(1))
            if not title:
                sm = _HEARTS_SUB_RE.search(blk)
                title = _clean_text(sm.group(1)) if sm else ""
            if not title or _PLACEHOLDER_TITLE_RE.search(title) or is_notice_event_title(title):
                continue  # 자리표시(HALL RENTAL 등)·휴업/휴관 안내문은 공연이 아니다
            um = _HEARTS_URL_RE.search(blk)
            url = html.unescape(um.group(1)) if um else ""
            if url.endswith("/feed/"):
                url = ""
            did = hashlib.sha1((url or "%s|%s" % (day.isoformat(), title)).encode("utf-8")).hexdigest()[:10]
            if did in seen:
                continue
            seen.add(did)
            lis = _HEARTS_LI_RE.findall(blk)
            lineup = []
            if lis:
                raw = _clean_text(re.sub(r"<br\s*/?>", " ", lis[0], flags=re.I))
                for nm in _split_lineup_slashes(raw):
                    nm = nm.strip(" ・")
                    if nm and nm not in ("出演", "出演者") and 1 < len(nm) <= 60 and nm not in lineup:
                        lineup.append(nm)
            open_t = start_t = price = ""
            if len(lis) > 1:
                info = _clean_text(lis[1])
                om = _HEARTS_OPEN_RE.search(info)
                if om:
                    open_t = "%02d:%s" % (int(om.group(1)), om.group(2))
                    start_t = _midnight_start(open_t, "%02d:%s" % (int(om.group(3)), om.group(4)))
                if "|" in info or "｜" in info:
                    price = re.split(r"[|｜]", info, 1)[1].strip()[:220]
            detail = {"lineup": lineup[:LINEUP_MAX], "openTime": open_t, "startTime": start_t, "timeText": "",
                      "price": price, "ticketLinks": _livehouse_ticket_hosts_links(blk), "goodsPrices": []}
            out.append({"site": site, "date": day.isoformat(), "title": title,
                        "detailUrl": url, "detailId": did, "detail": detail})
        except Exception:  # noqa: BLE001
            continue
    return out


# --- 新宿MARZ · GRIT at Shibuya · 秋葉原CLUB GOODMAN (omatsuri 플랫폼) ---
_OM_SPLIT = re.compile(r'(?=<div class="blog-entry event-wrap row")')
_OM_DATE_RE = re.compile(r'event-date="(\d{4}-\d{2}-\d{2})"')
_OM_HREF_RE = re.compile(r'<a href="(/events/\d+)">')
_OM_TITLE_RE = re.compile(r'<h2>\s*<a href="/events/\d+">(.*?)</a>\s*</h2>', re.S)
_OM_ACT_RE = re.compile(r'<p class="act">(.*?)</p>', re.S)
_OM_TIME_RE = re.compile(r'<p class="time">(.*?)</p>', re.S)
_OM_PRICE_RE = re.compile(r'<span class="ticket-price__label">(.*?)</span>', re.S)
_OM_OPEN_RE = re.compile(r"OPEN\s*(\d{1,2}):(\d{2})\s*/\s*START\s*(\d{1,2}):(\d{2})")


def parse_omatsuri_month(text: str, y: int, m: int, site: str = "marz", base_url: str = "") -> list:
    """omatsuri 플랫폼 월별 이벤트 목록(div.blog-entry.event-wrap row) → entries(detail 포함)."""
    out, seen = [], set()
    for blk in _OM_SPLIT.split(text or "")[1:]:
        try:
            dm = _OM_DATE_RE.search(blk)
            if not dm:
                continue
            iso = dm.group(1)
            if iso[:7] != "%04d-%02d" % (y, m):
                continue
            hm = _OM_HREF_RE.search(blk)
            tm = _OM_TITLE_RE.search(blk)
            if not hm or not tm:
                continue
            title = _clean_text(tm.group(1))
            if not title or _PLACEHOLDER_TITLE_RE.search(title) or is_notice_event_title(title):
                continue  # 자리표시(HALL RENTAL 등)·휴업/휴관 안내문은 공연이 아니다
            eid = hm.group(1).rsplit("/", 1)[-1]
            if eid in seen:
                continue
            seen.add(eid)
            lineup = []
            am = _OM_ACT_RE.search(blk)
            if am:
                atxt = _clean_text(re.sub(r"<(?:br|/span)\s*/?>", " / ", am.group(1), flags=re.I))
                for nm in re.split(r"\s*/\s*", atxt):
                    nm = nm.strip()
                    if nm and nm not in ("出演", "出演者") and 1 < len(nm) <= 60 and nm not in lineup:
                        lineup.append(nm)
            open_t = start_t = ""
            mm = _OM_TIME_RE.search(blk)
            if mm:
                ttxt = re.sub(r"\s+", " ", _clean_text(mm.group(1)))
                om = _OM_OPEN_RE.search(ttxt)
                if om:
                    oh, omi, sh, smi = (int(om.group(1)), om.group(2), int(om.group(3)), om.group(4))
                    if (oh, omi) != (0, "00") or (sh, smi) != (0, "00"):
                        open_t = "%02d:%s" % (oh, omi)
                        start_t = _midnight_start(open_t, "%02d:%s" % (sh, smi))
            prices = []
            for pm2 in _OM_PRICE_RE.findall(blk):
                t = _clean_text(pm2)
                if t and t not in prices:
                    prices.append(t)
            price = " / ".join(prices)[:220] if prices else ""
            detail = {"lineup": lineup[:LINEUP_MAX], "openTime": open_t, "startTime": start_t, "timeText": "",
                      "price": price, "ticketLinks": _livehouse_ticket_hosts_links(blk), "goodsPrices": []}
            out.append({"site": site, "date": iso, "title": title,
                        "detailUrl": (base_url.rstrip("/") + "/events/" + eid) if base_url else "",
                        "detailId": eid, "detail": detail})
        except Exception:  # noqa: BLE001
            continue
    return out


# --- AKIBAカルチャーズ劇場 (map.pigoo.jp JSON API, place_id=35) ---
def parse_pigoo_events(text: str, today: datetime.date = None, horizon: int = None,
                       site: str = "akibacultures") -> list:
    """map.pigoo.jp/events/get/list.json 응답 → entries(detail 포함). 전부 아이돌 일정."""
    try:
        doc = json.loads(text or "")
    except Exception:  # noqa: BLE001
        return []
    items = ((doc or {}).get("results") or {}).get("items") or []
    last_iso = ""
    if today is not None and horizon is not None:
        last_iso = (today + datetime.timedelta(days=horizon)).isoformat()
    out = []
    for it in items:
        try:
            ev = (it or {}).get("Event") or {}
            if str(ev.get("status")) == "2":
                continue  # 中止·취소 표기
            start = str(ev.get("start_date") or "")
            if len(start) < 10:
                continue
            iso = start[:10]
            if today is not None and iso < today.isoformat():
                continue
            if last_iso and iso > last_iso:
                continue
            title = _clean_text(ev.get("title") or "")
            if not title:
                continue
            eid = str(ev.get("id") or "")
            if not eid:
                continue
            open_t = _hhmm(start[11:16]) if len(start) >= 16 else ""
            od = str(ev.get("open_date") or "")
            open_raw = _hhmm(od[11:16]) if len(od) >= 16 else ""
            lineup = []
            for a in (it.get("Artists") or []):
                nm = _clean_text(((a or {}).get("Artist") or {}).get("name") or "")
                if nm and nm not in lineup:
                    lineup.append(nm)
            bits = []
            try:
                if ev.get("price"):
                    bits.append("前売 ¥%s" % "{:,}".format(int(ev["price"])))
                if ev.get("day_price"):
                    bits.append("当日 ¥%s" % "{:,}".format(int(ev["day_price"])))
            except (TypeError, ValueError):
                pass
            if ev.get("1drink") and ev.get("drink_price"):
                try:
                    bits.append("1ドリンク ¥%s別" % "{:,}".format(int(ev["drink_price"])))
                except (TypeError, ValueError):
                    pass
            ticket_links = []
            for u in (ev.get("reservation_url"), ev.get("general_url")):
                u = str(u or "").strip()
                if u.startswith("http") and u not in [x["url"] for x in ticket_links]:
                    ticket_links.append({"label": _ticket_label(u), "url": u})
            sales = []
            rs = str(ev.get("reserve_start_date") or "")
            re_ = str(ev.get("reserve_end_date") or "")
            if rs or re_:
                sales.append({"labelJa": "予約", "labelKo": "예약", "kind": "general",
                              "start": _iso_jst_naive(rs), "end": _iso_jst_naive(re_), "status": ""})
            detail = {"lineup": lineup[:LINEUP_MAX], "openTime": open_raw if open_raw and open_raw != "00:00" else "",
                      "startTime": _midnight_start(open_raw, open_t) if open_t else "", "timeText": "",
                      "price": " / ".join(bits)[:220], "ticketLinks": ticket_links, "goodsPrices": []}
            if sales:
                detail["ticketSales"] = sales
                ends = [s["end"] for s in sales if s.get("end")]
                if ends:
                    detail["saleEnd"] = max(ends)
            out.append({"site": site, "date": iso, "title": title,
                        "detailUrl": "https://map.pigoo.jp/events/view/%s" % eid,
                        "detailId": eid, "detail": detail})
        except Exception:  # noqa: BLE001
            continue
    return out


def _iso_jst_naive(value: str) -> str:
    """'2026-12-08 21:00:00'(JST 표기) → '2026-12-08T21:00+09:00'. 못 읽으면 빈 값."""
    s = str(value or "").strip()
    mm = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})[ T](\d{1,2}):(\d{2})", s)
    if not mm:
        return s[:10] if re.match(r"^\d{4}-\d{2}-\d{2}$", s) else ""
    return "%04d-%02d-%02dT%02d:%s+09:00" % (int(mm.group(1)), int(mm.group(2)), int(mm.group(3)),
                                             int(mm.group(4)), mm.group(5))


def parse_livehouse_month(text: str, y: int, m: int, site: dict, month_url: str = "") -> list:
    """회장별 월 페이지 → entries. parser 필드로 CMS 를 고른다(기본 bassontop)."""
    parser = site.get("parser", "bassontop")
    if parser == "deseo":
        return parse_deseo_month(text, y, m, site["key"], month_url)
    if parser == "creato":
        return parse_creato_month(text, y, m, site["key"], site.get("base_url", ""))
    if parser == "revoice":
        return parse_revoice_month(text, y, m, site["key"])
    if parser == "ldk":
        return parse_ldk_month(text, y, m, site["key"], month_url)
    if parser == "hearts":
        return parse_hearts_month(text, y, m, site["key"])
    if parser == "omatsuri":
        return parse_omatsuri_month(text, y, m, site["key"], site.get("base_url", ""))
    if parser == "pigoo":
        return parse_pigoo_events(text, None, None, site["key"])
    return parse_livehouse_calendar(text, site["key"])


def fetch_livehouse_detail_for(site_key: str, url: str, timeout: int = 20) -> dict:
    """회장 CMS 에 맞는 상세 파서로 상세 페이지를 읽는다."""
    site = LIVEHOUSE_BY_KEY.get(site_key) or {}
    parser = site.get("parser", "bassontop")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.getcode() != 200:
            raise SourceError("http %s" % resp.getcode())
        raw = resp.read().decode("utf-8", "replace")
    if parser == "creato":
        return parse_creato_detail(raw)
    if parser == "revoice":
        return parse_revoice_detail(raw)
    return parse_livehouse_detail(raw)


def attach_livehouse_details(events: list, prev_events=None, refresh: bool = False):
    """자동 수집 이벤트에 상세 페이지 정보를 붙인다. 실패해도 예외를 밖으로 내지 않는다.

    이전 자동 수집분에 같은 detailUrl의 파싱 결과가 있으면 다시 받지 않는다(부하 절약).
    detail_mode="month" 인 회장(DESEO)은 월 페이지 파싱에 이미 상세가 붙어 있어 요청하지 않는다.
    """
    cache = {}
    for e in prev_events or []:
        if isinstance(e, dict) and e.get("detailUrl") and e.get("detailParsed") and "goodsPrices" in e:
            cache[e["detailUrl"]] = e
    stats = {"detail_cached": 0, "detail_fetched": 0, "detail_failed": 0}
    todo = []
    for ev in events:
        site = LIVEHOUSE_BY_KEY.get(ev.get("sourceSite") or "") or {}
        if site.get("detail_mode") == "month":
            continue
        url = ev.get("detailUrl")
        if not url:
            continue
        prev = cache.get(url)
        if not refresh and prev:
            for k in _DETAIL_FIELDS:
                if k in prev:
                    ev[k] = prev[k]
            # 캐시에 남은 옛 안내문 출연진('詳細画像をご確認下さい。' 등)은 물려받지 않는다.
            strip_placeholder_lineup(ev)
            stats["detail_cached"] += 1
        else:
            todo.append(ev)

    def _one(ev):
        try:
            with extra_sources.host_semaphore(ev["detailUrl"]):
                d = fetch_livehouse_detail_for(ev.get("sourceSite") or "", ev["detailUrl"])
                time.sleep(0.4)  # 상대 사이트 부하 최소화(6스레드 유지, 회장 호스트별 동시 3 이하)
            return ev, d, None
        except Exception as exc:  # noqa: BLE001 - 개별 페이지 실패는 그 카드만 비워 둔다
            return ev, None, type(exc).__name__

    if todo:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as pool:
            for ev, d, _err in pool.map(_one, todo):
                if d is None:
                    stats["detail_failed"] += 1
                    continue
                _decorate_from_detail(ev, d)
                stats["detail_fetched"] += 1
    return stats



def date_span(ev: dict):
    start = datetime.date.fromisoformat(ev["start"])
    end = datetime.date.fromisoformat(ev["end"])
    d = start
    while d <= end:
        yield d
        d += datetime.timedelta(days=1)


# 비아이돌 밴드 제외 규칙 (2026-12-27) — 출연진·제목 목록과 대조 규칙은
# idol_extra_sources.NON_IDOL_BAND_NAMES / is_non_idol_band_text 한 곳에 둔다.
# 라이브하우스·포털 자동 수집과 빌드 어느 경로로 왔든 공연 제목·출연진에 밴드 이름이 있으면 뺀다.
def is_non_idol_band_event(ev: dict) -> bool:
    """공연 제목(artist)·공연명(title)·출연진(lineup)에 비아이돌 밴드 이름이 있으면 True."""
    if not isinstance(ev, dict):
        return False
    # oshi(오시카츠) 카테고리는 일반 아티스트·록페스(見放題東京·RADIO CRAZY 등)의 의도된 분류다.
    # 밴드 이름이 출연진에 있어도 oshi 이벤트는 이 규칙으로 거르지 않는다(T-363).
    if str(ev.get("cat") or "") == "oshi":
        return False
    parts = [ev.get("artist"), ev.get("title")]
    parts.extend(str(x) for x in (ev.get("lineup") or []))
    return extra_sources.is_non_idol_band_text(" ".join(str(p) for p in parts if p))


def drop_non_idol_band_events(events: list):
    """비아이돌 밴드 이름이 있는 이벤트를 빼고 (남긴 목록, 뺀 수)를 돌려준다."""
    kept, dropped = [], 0
    for ev in events or []:
        if is_non_idol_band_event(ev):
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


# お笑い 전용 회장 기본 제외 가드 (2026-12-29 라운드8) — 아카네 お笑い 극장 오염 전수 감사(comedy_theater_audit.json).
# お笑い 극장(舞台袖·新宿バッシュ!!·よしもと漫才劇場 등) 공연은 아이돌 공연이 아니다. 포털(TIGET·TicketDive)이
# 장르 태그 없이 회장·출연진만 넣어도 お笑い 전용 회장이면 처음부터 뺀다(재발 방지).
# 회장 이름은 NFKC·공백 제거·소문자로 맞춘 뒤 포함 여부를 본다.
# ⚠ 실제 아이돌도 쓰는 회장(座・高円寺2·シアターミネルヴァ·浅草花劇場·YES THEATER·A Talk Club WOOFER·下北沢LIVEHOLIC·
#   Music Bar LIVEHOLIC 下北沢 등)은 절대 넣지 않는다 — 그런 공연은 정확한 이벤트 ID(MANUAL_DROP_EVENT_IDS)로만 뺀다.
#   (전수 dry-run 2026-12-29: 라이브 이벤트 3,048개 중 이 가드에 걸린 것은 아래 6개 お笑い 공연뿐, 진짜 아이돌 공연 0건.)
OWARAI_ONLY_VENUE_KEYWORDS = (
    "舞台袖", "楽屋A", "新宿バッシュ", "よしもと漫才劇場", "森ノ宮よしもと",
    "ルミネtheよしもと", "なんばグランド花月", "よしもと祇園花月", "よしもと∞ホール", "ヨシモト∞ホール",
    "浅草東洋館", "浅草演芸ホール", "新宿末広亭", "関交協ハーモニックホール",
)


def _owarai_venue_norm(venue: str) -> str:
    s = unicodedata.normalize("NFKC", str(venue or "")).lower()
    return re.sub(r"[\s　・]+", "", s)


_OWARAI_ONLY_VENUE_KEYS = tuple(_owarai_venue_norm(k) for k in OWARAI_ONLY_VENUE_KEYWORDS)


def is_owarai_only_venue_event(ev: dict) -> bool:
    """お笑い 전용 회장에서 열리는 공연이면 True (아이돌 공연 아님 — 기본 제외)."""
    if not isinstance(ev, dict):
        return False
    if str(ev.get("cat") or "") == "oshi":      # oshi(아티스트·록페스)는 의도된 분류 — 거르지 않는다
        return False
    venue = _owarai_venue_norm(ev.get("venue") or "")
    if not venue:
        return False
    return any(k in venue for k in _OWARAI_ONLY_VENUE_KEYS)


def drop_owarai_only_venue_events(events: list):
    """お笑い 전용 회장 이벤트를 빼고 (남긴 목록, 뺀 수)를 돌려준다."""
    kept, dropped = [], 0
    for ev in events or []:
        if is_owarai_only_venue_event(ev):
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


# 비아이돌 전용 회장 기본 제외 가드 (2026-12-29 라운드9) — 사진 촬영 전용 스튜디오.
# スタジオエコロ(STUDIO ECOLO)에서 열리는 이벤트는 전부 촬영회(グラヴィティ撮影会·RIPGIRLS新年撮影会·全東京写真連盟 水着撮影会)로
# 라이브 공연이 아니다. 포털(TIGET·TicketDive)이 장르 태그 없이 회장만 넣어도 처음부터 뺀다(재발 방지).
# dry-run(전체 planner 3,044 + portal 2,857, 2026-12-29): 24건 전부 촬영회, 프로필 보유(커버) 팀 충돌 0건.
# ⚠ 제목 키워드 "撮影会" 는 절대 가드하지 않는다 — 실제 아이돌 사진회·체키회 제목에도 쓰여 오탐 13건(おちゃメンタル☆パーティー 等) 확인.
#   순수 촬영회·즉매회·DJ/踊ってみた 이벤트는 정확한 이벤트 ID(MANUAL_DROP_EVENT_IDS)로만 뺀다.
NON_IDOL_VENUE_KEYWORDS = ("スタジオエコロ", "STUDIO ECOLO")


def _non_idol_venue_norm(venue: str) -> str:
    s = unicodedata.normalize("NFKC", str(venue or "")).lower()
    return re.sub(r"[\s　・]+", "", s)


_NON_IDOL_VENUE_KEYS = tuple(_non_idol_venue_norm(k) for k in NON_IDOL_VENUE_KEYWORDS)


def is_non_idol_venue_event(ev: dict) -> bool:
    """비아이돌 전용 회장(사진 촬영 스튜디오)에서 열리는 공연이면 True (아이돌 공연 아님 — 기본 제외)."""
    if not isinstance(ev, dict):
        return False
    if str(ev.get("cat") or "") == "oshi":      # oshi(아티스트·록페스)는 의도된 분류 — 거르지 않는다
        return False
    venue = _non_idol_venue_norm(ev.get("venue") or "")
    if not venue:
        return False
    return any(k in venue for k in _NON_IDOL_VENUE_KEYS)


def drop_non_idol_venue_events(events: list):
    """비아이돌 전용 회장(사진 촬영 스튜디오) 이벤트를 빼고 (남긴 목록, 뺀 수)를 돌려준다."""
    kept, dropped = [], 0
    for ev in events or []:
        if is_non_idol_venue_event(ev):
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


def livehouse_collection_degraded(auto_report: dict, prev_events: list, events: list) -> bool:
    """라이브하우스 자동 수집이 status=ok 인데도 페이지 절반 이상이 네트워크 오류로 실패해
    수집 결과가 직전 스냅샷보다 줄었으면 True (직전 스냅샷 유지).

    2026-12-29 사례: GitHub Actions 러너에서 clubdrop·beyond 등 주요 사이트가 한꺼번에 URLError 로
    실패(pages_ok 40 · pages_failed 65)했는데도 status=ok 로 처리돼 라이브하우스 일정이 통째로
    사라지고 팀 DB 가 4,604→4,436 으로 줄었다."""
    rep = auto_report or {}
    if rep.get("status") != "ok":
        return False
    try:
        ok_pages = int(rep.get("pages_ok") or 0)
        failed_pages = int(rep.get("pages_failed") or 0)
    except (TypeError, ValueError):
        return False
    return failed_pages > ok_pages and len(prev_events or []) > len(events or [])


# 수동 이벤트 제외 (2026-12-27, T-363 아카네 데이터 QA) -------------------------------
# 이름 규칙만으로 거르면 오탐이 나는 건 공연 ID를 정확히 지정해 뺀다.
MANUAL_DROP_EVENT_IDS = frozenset({
    # 久遠(록 밴드) 3rd EP「万華鏡」Release Tour 大阪編 — '久遠'이라는 동명 아이돌과 혼동 금지.
    # 이름 규칙이 아니라 이 공연 ID만 정확히 뺀다(auto-clubdrop-58179).
    "auto-clubdrop-58179",
    # 2026-12-28 아카네 전수 QA(akane_qa_20261228.csv) 확정 — 「지하 제외/재분류 추천」 33건 중
    # 아직 남아 있던 32건. 이름 규칙(전역 차단)은 같은 아티스트의 다른 날 공연·QA 보류(확인 필요) 건까지
    # 함께 빼는 오탐이 있어(ヒトリエ → HITORI-ATELIER 확인 필요, Neu:NOIZ·ぼっちぼろまる 다른 날 등)
    # 공연 ID를 정확히 지정해 뺀다. 이미 제거된 脱出ゲーム(portal-tick-7b1a1586bc)은 제외.
    # (a) DJ·클럽 2
    "portal-even-a2368aeba2",   # 電脳一舞踏会 -納年祭- (ZEROTOKYO, 클럽 DJ 행사)
    "portal-even-83c911bba3",   # DJ和 ワンマンライブ「NIJIKAI with DJ和」
    # (b) 게임·방탈출 1
    "portal-even-f9fa18b0a3",   # ポケモンデー直前スペシャルステージ「あつまれ！ポケモン１０２５フェス」
    # (c) 방송·시상 2
    "portal-even-e1a10784bb",   # 第６８回輝く！日本レコード大賞
    "portal-even-80ee32f000",   # COUNTDOWN CONCERT 2026-2027 STARTO to WORLD (기성 일본 아이돌 합동)
    # (d) 밴드·록·일반 아티스트 15
    "auto-clubdrop-45490",      # 新神楽忘年会 愛と誠2026 4th Day (DROP, 밴드 송년회)
    "auto-starlounge-25862",    # Came Channel キャメちゃん BAND LIVE!! Vol.2
    "auto-heartsplus-3cff006906",  # ALLiCA ONE MAN TOUR2026〜東京〜FINAL
    "portal-idol-0bd7eb99ae",   # NEW HORIZON FEST 2026 (04 Limited Sazabys · Age Factory · coldrain)
    "auto-starlounge-25682",    # defspiral new year live『RISING LIGHT 2027』
    "auto-marz-44913",          # ライブナタリー “髭 × SPARTA LOCALS”
    "auto-beyond-56137",        # LIQUIDTIME MOVEMENT × URBAN CRUISE pre.【LIQUIDTIME CRUISING】
    "portal-tick-918d6d5c74",   # ↑와 같은 공연의 TicketDive 중복 행 — auto-beyond-56137 삭제로 숨어 있던 같은 공연이 드러나지 않게 함께 뺀다.
    "auto-marz-48236",          # ANCIENT MYTH presents 2MAN SERIES “MYTHIC DUEL” 08 - FINAL!
    "auto-shangrila-9852",      # HITORI-ESCAPE 2027 FIRST ESCAPE SOLD OUT (ヒトリエ)
    "portal-even-39b0abbc31",   # ネクライトーキー ワンマンライブ＜ゴーゴートーキーズ！定期演奏会～QUATTRO編～2027＞
    "portal-gori-ce69a180e9",   # ゼロフェス2027 (GORILLA HALL · 록/밴드 페스)
    "auto-starlounge-25753",    # X.Y.Z.→A LIVE 2027 「Go On!」
    "auto-goodman-47290",       # 【DAY TIME】真昼の脳髄伝説2【筋少コピバン】東日本脳髄液【ワンマンライブ】
    "auto-starlounge-25839",    # Neu:NOIZ Tour 2027 → Underground Parade ←
    "auto-deseo-e07a647adb",    # THE BEETHOVEN PREMIUM ONEMAN 「Darkness of Decadence Ⅷ」
    # (e) 성우·애니 11
    "portal-idol-fcf768df11",   # KoeLaLa Vol.5 1部 (성우 카라오케, MsmileBOX渋谷)
    "portal-idol-f6025e141b",   # KoeLaLa Vol.5 2部
    "portal-even-5e7fd75c1b",   # 吉武千颯 2nd 싱글 릴리스 이벤트 HMV＆BOOKS SHIBUYA 2部
    "portal-even-04343fd42c",   # 斉藤壮馬 5th EP「nameless」リリースイベント 第1部
    "portal-even-5b1f02d548",   # 『コードギアス 奪還のロゼ』Blu-ray BOX 발매기념 릴리스 이벤트
    "portal-live-8e357b285c",   # 青二OFAファンミーティング 漢祭り ～いつも、ありがとう～
    "portal-even-265e783d06",   # 吉武千颯 2nd 싱글 릴리스 이벤트 タワーレコード錦糸町パルコ店
    "portal-even-00ddb0eb5b",   # 小澤亜李と佐藤日向は素直なふたり～チンフェス2027～ 第2部
    "portal-even-27fad8bdf6",   # LIVE Blu-ray『蒼井翔太 LIVE 2026 WONDER lab. LIMITLESS』발매기념
    "portal-even-0151439b2b",   # Irino Miyu Birthday Event 39 -Thank you- ＜1部 トーク＆ミニライブ＞
    "portal-even-345b9b819c",   # ライブBlu-ray「雨宮天 Live Event 2026 -Room Theory-」발매기념
    # (f) 토크·낭독 1
    "auto-heartsnext-5028223405",  # ぼっちぼろまる弾き語り&トークライブ「ぼろ語り Vol.13」
    # (g) 같은 성우 이벤트 시리즈의 형제 회차 5건 — 포털 캐시에는 있었지만 merge 중복 규칙에 가려져
    #     플래너에 없던 1부/2부·2회째·3회째. 위 성우 이벤트를 빼면 같은 시리즈의 다른 회차가
    #     드러나 地下/후보 팀이 새로 생기므로(井上ほの花·坂倉花 등) 시리즈를 함께 뺀다.
    "portal-even-8d4ddb7f77",   # 吉武千颯 2nd 싱글 릴리스 이벤트 HMV＆BOOKS SHIBUYA 1部
    "portal-even-9d5b6931ad",   # 斉藤壮馬 5th EP「nameless」リリースイベント 第2部
    "portal-even-47f8b2e4b4",   # 小澤亜李と佐藤日向は素直なふたり～チンフェス2027～ 第1部
    "portal-even-84d52d183f",   # LIVE Blu-ray『蒼井翔太 LIVE 2026 WONDER lab. LIMITLESS』발매기념 【2回目】
    "portal-even-c5aba55a93",   # ↑ 같은 릴리스 이벤트【3回目】
    # 2026-12-28 T-402 세나님 제보 정리 — BUKIMI BIRTH DAY EVENT「THE SPOOKY#6 -666-」(12/28 新宿Zirco Tokyo).
    # 출연진 ジグソウ / 月時雨に花束を / FUR / 蜈蚣 / ミスイ = 전원 V계 록 밴드(아이돌 0).
    # 新宿Zirco Tokyo 공식 스케줄 https://zirco-tokyo.jp/schedule/detail/53468 · TicketDive
    # https://ticketdive.com/event/QrHlKzlOesiHfysxvjQe · 각 밴드 공식 사이트/X 로 확인 → 아이돌 공연이 아니다.
    # 아카네 QA(공연 33건 제외)와 같은 방식으로 공연 ID 정확 일치로 뺀다. 이름 규칙(NON_IDOL_BAND_NAMES)은
    # 같은 밴드들의 다른 V계 공연(1/7 ジグソウ 원맨·1/13 4MAN·2/17 蜈蚣×ジグソウ 등)까지 팀과 함께 지워져
    # 'artist 분리' 확인이 불가능해 쓰지 않는다.
    "auto-zirco-53468",
    # 2026-12-29 라운드8 스캔 — お笑い 극장 오염(comedy_theater_audit.json). お笑い(개그·토크) 공연 ID 를 정확 일치로 뺀다.
    # 포털(TIGET·TicketDive·LivePocket)이 장르 태그 없이 아이돌 카테고리로 받아온 순수 개그 라이브 9건.
    # 회장 가드(OWARAI_ONLY_VENUE_KEYWORDS)는 舞台袖·新宿バッシュ!! 6건만 잡고, 座・高円寺2·シアターミネルヴァ·
    # A Talk Club WOOFER 는 아이돌도 쓰는 회장이라 ID 로만 뺀다.
    "portal-tige-240225f15e",   # 二足のわらじvol.290 (舞台袖, 2026-12-29) — 兼業芸人ネタバトル, 17팀 전원 게이닌
    "portal-tick-bef001dd4e",   # 1/5 東京御笑博覧会 (座・高円寺2) — 「様々な芸人が集結した豪華ネタライブ」
    "portal-tick-1b12649ef1",   # ピンピン魂！ (新宿バッシュ!!) — 「ピンネタのみによるネタライブ」
    "portal-tick-6e0389fb7a",   # 1/6ぶちぬき魂！プレーオフ (新宿バッシュ!!)
    "portal-tick-32741a0ff5",   # 12/30 FLASH (新宿バッシュ!!)
    "portal-tick-396836b518",   # 12/30 ろくろっ首 (新宿バッシュ!!)
    "portal-tick-8c56ec25b5",   # 12/30 さよなら午年ライブ〜馬バイバイ〜 (新宿バッシュ!!)
    "portal-tige-d00b200400",   # V-1グランプリ2027 (シアターミネルヴァ) — 「ビクター若手芸人によるガチンコバトル」
    "portal-live-ad5747323a",   # 第7回「万馬券で一緒に乾杯ライブ」日経新春杯編 (A Talk Club WOOFER) — 경마 예상가·작가·게이닌 토크
    # ※ portal-tige-99612568b0 「音喜利」(2027-01-07 Music Bar LIVEHOLIC 下北沢)는 유지 — 밴드맨·아이돌이
    #    개인 명의로 나오는 혼합 大喜利 라이브라 뺄 수 없다.
    # 2026-12-29 라운드9 스캔 — 순수 사진 촬영회·즉매회 11건 + 순수 클럽 DJ·踊ってみた 3건(이벤트 ID 정확 일치).
    #  (회장 가드 NON_IDOL_VENUE_KEYWORDS 는 スタジオエコロ 계열만 잡는다 — 나머지 회장은 아이돌도 써서 ID 로만 뺀다.)
    # (a) 촬영회 11 — 라이브 공연이 아닌 사진 촬영 세션·즉매회
    "portal-tick-7edb2b13ab",   # 全東京写真連盟 新春スタジオ水着撮影会（エコロ スカイ） (2027-01-03 STUDIO ECOLO 2F SKY)
    "portal-tick-fe850c10ab",   # RIPGIRLS新年撮影会2027 (2027-01-09 スタジオエコロ)
    "portal-tige-044d3b25b9",   # グラヴィティ撮影会_三森みな (2027-01-10 スタジオエコロ)
    "portal-tige-0a81a5082f",   # グラヴィティ撮影会_小日向ゆめ (2027-01-10 スタジオエコロ)
    "portal-tige-0f1b2a4d79",   # グラヴィティ撮影会_雨宮いおん (2027-01-10 スタジオエコロ)
    "portal-tige-317a887ed4",   # グラヴィティ撮影会_細谷要凪 (2027-01-10 スタジオエコロ)
    "portal-tige-8038640eba",   # グラヴィティ撮影会_月乃りな (2027-01-10 スタジオエコロ)
    "portal-tige-b9e6e96ae1",   # グラヴィティ撮影会_高本真緒 (2027-01-10 スタジオエコロ)
    "portal-tige-192ff4a07c",   # Peony撮影会 (2027-01-09 gallery o2)
    "portal-tige-d883c1815e",   # 2026.最後の撮影会 (2026-12-29 上野駅公園口前ロータリー)
    "portal-tick-604e6da199",   # フェチフェス33（18禁イベント） (2027-02-11 東京文具共和会館 — 즉매회·퍼포먼스)
    # (b) 순수 클럽 DJ·踊ってみた 3 — 아이돌 라이브 아님
    "portal-even-b088659b37",   # VIRAL(2026.12.30) (ZEROTOKYO — 올나이트 클럽 DJ 이벤트)
    "portal-tige-638895b2fe",   # 渋谷 パーティースペ | 忘年会Party (2026-12-29 予約制DJバー SWIPE池尻大橋)
    "portal-tige-0f4c06243c",   # ♡♡(すき)しか勝たん！vol.6 - 年末スペシャル - (2026-12-30 クラブ マーキュリー — 踊ってみたイベント)
    # 2026-12-29 라운드11 (#113874 세나님 캡처) — YEAR END FESTIVAL☆2026-2027「浪漫チック★大暴走!?」 (SHIBUYA DESEO, 2026-12-31).
    # V계·아트팝 밴드/솔로 15팀(전원 artist)만 출연 — 아이돌 없음 → 공연 자체를 뺀다.
    # 근거: https://thebenjamin.jp/schedule.php?id=1032 · http://www.deseo.co.jp/schedule/2026-12 (라운드11 스캔 event_drop_candidates).
    "auto-deseo-0999f1432b",
    # 2026-12-29 라운드11 스캔 event_drop_candidates 중 안전한 것(FP 0) — 비아이돌 전용 공연 7건.
    "auto-beyond-58211",        # Core Change!! Docking, Go!! (2027-03-23 アメリカ村BEYOND) — 밴드 4팀(3939GIRLY·SkaPunCelt·Skade·ノーサイド・アウトサイダー)
    "portal-idol-6c0365eb53",   # 八王子RIPS&MatchVox 年末！八王子わっしょい 第四夜 (2026-12-29 八王子Match Vox) — CELCY·Recca
    "portal-even-08938dc572",   # 岸谷香感謝祭2027 ～ガチで対バン！4番勝負～ 矢井田瞳×岸谷香/Unlock the girls (2027-02-13 EXシアター六本木)
    "portal-even-143832a9ae",   # 岸谷香感謝祭2027 和田唱 and HIS BAND×岸谷香/Unlock the girls (2027-02-14 EXシアター六本木)
    "portal-even-e494b66129",   # 岸谷香感謝祭2027 LINDBERG×岸谷香/Unlock the girls (2027-02-21 なんばHatch)
    "portal-even-7314e1f22b",   # 岸谷香感謝祭2027 スターダスト☆レビュー×岸谷香/Unlock the girls (2027-02-23 豊洲PIT)
    # 2026-12-30 라운드12 스캔 — 年越しなんちゃらフェス 중복 쌍: 공식 유지 portal-tige-ec9d857d76(TIGET 550190, 渋谷La.mama 공식 등록·15팀 전체 라인업)
    #  + 개인 예약 폼 portal-tige-d5e3f2ce48(TIGET 550471, 小日向由衣専用予約フォーム·일부 멤버 누락·줄 중복) 제거.
    #  두 행 모두 2026-12-31 渋谷La.mama OPEN 20:00/START 20:30 ¥3,000(+D) 같은 공연 — 중복.
    "portal-tige-d5e3f2ce48",
    # 2026-12-31 T-373 「제외 추천 공연」 잔존 2건 — 모두 chika 오분류(비아이돌).
    #  · portal-tick-a65e321ded: 『菅原龍平ワンマンライブ、令和九年もピンチ〜アフターレコ発弾き語り』(2027-01-11 下北沢RHAPSODY) —
    #    솔로 어쿠스틱 싱어송라이터(弾き語り) 공연. 공식 TicketDive https://ticketdive.com/event/rhapsody011127.
    #  · portal-tick-1d7ca686de: しりあがり寿presents新春！(有)さるハゲロックフェスティバル'27 〜ロック50史 (6×9＝54)〜 (2027-01-16 新宿LOFT) —
    #    록/예술 복합 페스(TicketDive https://ticketdive.com/event/sarufes27) · 라인업 전원 artist(ROUND8_BAND_ARTIST) 확인.
    "portal-tick-a65e321ded",
    "portal-tick-1d7ca686de",
})

# 중복 공연 정리 (2026-12-27, 아카네 T-363) — 같은 공연이 서로 다른 출처에서 따로 들어와 카드가 두 장씩 보이면
# 정보가 더 많은 쪽을 남기고 아래 id 를 뺀다(재수집돼도 다시 안 붙는다).
# 1차 — 오늘(12/27) 4쌍:
# - portal-idol-80668cb083 (LuvHz 연말긴급단독공연, 아이돌라이브포탈) → auto-varon-58035 유지 (VARON 공식 일정·가격·티켓·당일권)
# - portal-even-748b7b66a0 (みんがる DAY 12:30, 이벤타노트) → portal-idol-537c98d45c 유지 (TicketDive 링크)
# - portal-even-207145caa2 (みんがる NIGHT 18:00, 이벤타노트·DAY 티켓 링크 오류) → portal-idol-2e9e93015a 유지 (TicketDive NIGHT 링크)
# - portal-even-61bdce09f3 (HEROINES X'mas 12:00, 이벤타노트) → portal-zepp-5fad5c0ee3 유지 (Zepp 공식·출연진 상세)
# 2차 — T-363 2순위 확정 중복 14건 (다른 회장 표기·제목으로 잡힌 같은 공연 쌍):
# - portal-tick-3c098e5c8c → portal-idol-e6b9b8c95c (12/28 ちょこみんと初単独公演, idolgenba 유지)
# - portal-tick-56423fdde8 → portal-idol-a577aae8bb (12/31 RISING 2026 ▶︎2027, idolgenba 유지)
# - portal-tick-321549d1e7 → portal-idol-3647496e31 (1/9 #キラピュランド vol.3, idolgenba 유지)
# - portal-even-5fa0410aa0 → portal-tick-034f5a002d (1/20 feelNEO大阪定期公演, 판매 일정·티켓 링크 있는 TicketDive 유지)
# - portal-even-e1d8c7ad9e → portal-live-54dea76015 (2/5 Hexagram-望まひろLAST LIVE-, 라인업·티켓 풍부한 LivePocket 유지)
# - portal-idol-098da0bf17 → portal-idol-8de3d5bebb (1/6 星宙きらり生誕LIVE《単独編》17:30, OPEN·티켓 있는 idolgenba 유지)
# - portal-idol-9af47a8d9e → portal-idol-79eddc3036 (1/6 同 공연 19:00 대반편, OPEN 18:30 있는 idolgenba 유지)
# - portal-even-265052a174 → portal-tick-af5c103835 (1/31 ケセラブルー デビューライブ, 판매 일정·티켓 링크 있는 TicketDive 유지)
# - portal-zepp-13fe56bc23 → portal-live-e5b5d871ce (2/10 おこさまぷれ〜と。10th, 판매 일정·가격·티켓 링크 있는 LivePocket 유지)
# - portal-live-933803f33e → ateez-kobe-20270213 (2/13 ATEEZ, K-POP 손 큐레이션 정본 유지)
# - portal-live-12d5169415 → ateez-kobe-20270213 (2/14 ATEEZ, K-POP 손 큐레이션 정본 유지)
# - portal-live-fc1ed07733 → andteam-kobe-20270203 (2/4 &TEAM, K-POP 손 큐레이션 정본 유지)
# - portal-idol-726df056de → portal-tick-a0b5236f4f (12/31 25:45/26:00 표기 → TicketDive 공식 1/1 1:45/2:00)
# - kr-auto-ticketlink-66731 → cnblue-seoul-20270220 (2/20~21 CNBLUE, 2027 H1 손 큐레이션 정본 유지)
# 3차 — 2027-01-03 오사카 중복 1쌍 (2026-12-27 세나님 확인 요청):
# - portal-tick-0dc337793f (TicketDive 13risingmiko) → portal-idol-30a88ae011 (idolgenba 유지 — 같은 공연·같은
#   TicketDive 링크·같은 11:30/11:50·같은 출연 ボクセカ/CRYZ. idolgenba 쪽이 회장 정식명(心斎橋Bigtwin Diner SHOVEL)·
#   최근접역까지 더 상세).
# · ディノゾール 冬子・REX生誕 auto-varon-58550(11:40/12:10 対バン編) vs portal-tige-4851eafbdc(17:30 生誕クエスト)는
#   TIGET 이벤트 ID(548241 vs 543273)·개장 시각이 달라 같은 날 昼/夜 별개 공연 → 중복 아님, 둘 다 유지.
DUPLICATE_EVENT_DROP_IDS = (
    "portal-idol-80668cb083",
    "portal-even-748b7b66a0",
    "portal-even-207145caa2",
    "portal-even-61bdce09f3",
    "portal-tick-3c098e5c8c",
    "portal-tick-56423fdde8",
    "portal-tick-321549d1e7",
    "portal-even-5fa0410aa0",
    "portal-even-e1d8c7ad9e",
    "portal-idol-098da0bf17",
    "portal-idol-9af47a8d9e",
    "portal-even-265052a174",
    "portal-zepp-13fe56bc23",
    "portal-live-933803f33e",
    "portal-live-12d5169415",
    "portal-live-fc1ed07733",
    "portal-idol-726df056de",
    "kr-auto-ticketlink-66731",
    "portal-tick-0dc337793f",
    # 2026-12-27: LuvHz 年末単独公演(TIGET 549265) = VARON 자동 수집 auto-varon-58035 와 같은 공연.
    "portal-tige-73e4a355a8",
    # 2026-12-27 T-373: 12/27 ワチャチャライブ 12月東京定期 중복 1쌍 —
    # portal-idol-83d5cea311(idolgenba, 13:00/13:30 · 会場 'Akihabara CafeBar & EventSpace Galaxy')을 빼고
    # portal-tick-b2c15c51be(TicketDive 공식 https://ticketdive.com/event/vLoGFrA5Czx0iXcVpQ6k, 12:15/12:45 · 秋葉原Galaxy) 유지.
    "portal-idol-83d5cea311",
    # 2026-12-28 T-375 (아카네 QA) — 오늘(12/28) 하라주쿠 이벤트가 두 줄로 겹침:
    # 정본 portal-idol-145ae55f55(原宿AF GALLERY · 공식 TicketDive https://ticketdive.com/event/L8Q8ku6veWDVvoztiMm4)만 유지하고
    # 같은 이벤트를 'ASOBIFACTORY' 표기로 따로 받은 idolgenba 중복 행 portal-idol-210306936e 를 뺀다.
    "portal-idol-210306936e",
    # 2026-12-28 T-375 (아카네 QA) — 오늘(12/28) まんぷく祭～2026年ありがとう♡年末SP〜 이중 2행:
    # 주최자 정본(idolgenba · portal-idol-2a005de762 · TicketDive https://ticketdive.com/event/thankyou2026 · BUZZ LIVE 渋谷)만 유지하고
    # idol_live 포털 중복 행 portal-idol-440a38a9bb(SHIBUYA BUZZLIVE) 를 뺄다.
    "portal-idol-440a38a9bb",
    # 2026-12-30 18:30 X 게시물 사전 검수(유키 · 접수 큐 116행) — 2026-12-31 오사카 중복 3쌍 + 같은 날 추가 2건.
    # ① 心斎橋VARON 11:30 — 공식 VARON 스케줄 auto-varon-57584(風神・雷神年末SP · 前売 ¥2,500/当日 ¥3,000 · 1D별도) 유지.
    #    TIGET 546003(https://tiget.net/events/546003)도 같은 공연 — 같은 心斎橋VARON 11:00/11:30 · ¥2,500 · 같은 8팀 라인업.
    #    idolgenba가 'chemical reaction 番外編 XmasS' 라는 다른 제목으로 따로 받은 portal-idol-80d12d0c7d 를 뺀다.
    "portal-idol-80d12d0c7d",
    # ② Fairy-Tales大阪 13:00 — 공식 TIGET 550539(https://tiget.net/events/550539): ｢サウドノート年末わっしょい！フェアテやけど！｣
    #    会場 Fairy-Tales大阪 · ¥1,000+1D · 12:45 OPEN/13:00 START. 25팀 전체 라인업이 있는 idolgenba
    #    portal-idol-4aa8858f7a 를 정본으로 유지(EVENT_FIELD_PATCHES에서 제목·회장·시간·가격 보정),
    #    회장을 'LIVEHOUSE SOUNDNOTE OSAKA(サウンドノート大阪)' · START 12:45 로 잘못 받은 idolwatch 행 portal-idol-d8d574ee62 를 뺀다.
    "portal-idol-d8d574ee62",
    # ③ SOUNDNOTE OSAKA 14:30 — 공식 TIGET 547725(https://tiget.net/events/547725): ｢少女再生~柊ゆう復活祭~｣ · OPEN 14:15/START 14:30 ·
    #    一般 ¥1,300+1D / 特典付優先 ¥3,000+1D. idolgenba portal-idol-e5085d5b98(시간·가격·TIGET 링크 있음) 유지,
    #    開場 시각 14:15를 START 로 읽고 3팀뿐인 idol_live portal-idol-be33bde798 를 뺀다.
    "portal-idol-be33bde798",
    # ④ 추가 발견 — 大阪ルイード 12/31 さんきゅー2026→うぇるかむ2027. 공식 RUIDO 스케줄
    #    https://ruido.org/osaka/2026/sche-12/12-31mn.html · TIGET 540402: OPEN 21:45/START 22:15 · 前売 ¥4,000/当日 ¥4,500 (+2D 별도) ·
    #    イエスハッピー！/スワンスワンズ/ミライスカート⁺/LILY&YU. idolgenba portal-idol-1c1e398670(3팀) 유지
    #    (EVENT_FIELD_PATCHES에서 시간·가격·4팀 라인업 보정), 개장 시각 21:45를 START 로 표시하고 2팀뿐인 idol_live
    #    portal-idol-91b253f3e4 를 뺀다.
    "portal-idol-91b253f3e4",
    # ⑤ 추가 발견 — アメリカ村 DROP 20:00 にゃんにゃん倶楽部(idolgenba portal-idol-5ee8381f7a).
    #    밴드 にゃんにゃん倶楽部 공식 사이트가 같은 날 같은 회장 '賑やかしコピバン出演(보통 공연 아님·자기 곡 연주 없음)'으로 안내하고,
    #    DROP 공식 스케줄 auto-clubdrop-53347(Dromatsuri pre COUNTDOWN DROP 26/27 · 20:00 · バンドにゃんにゃん軽音部)이 같은 공연이라
    #    별도 공연이 아니라 Dromatsuri 카드 안의 밴드 출연 → 중복 행을 뺀다.
    #    https://www.clubdrop.jp/schedule/detail/53347 · https://nyanx2club.bitfan.id/schedules/133238
    "portal-idol-5ee8381f7a",
    # 2026-12-30 23:15 유키 전체 QA (접수 큐 118행 · B2) — 오늘(12/30) 오사카 중복 2쌍. 회장 표기만 다른 같은 공연.
    # ① SHOW IN OSAKA 16:20 — 공식 TicketDive https://ticketdive.com/event/SHOWINOSAKA1230 (会場 Live Bar BK ·
    #    開場 16:00 / 開演 16:20 · うぃるめり！/むげんこんぜ · 주최 スクラムエンタテインメント).
    #    회장 정식명 'Music&Sound Live Bar BK'(西心斎橋2-18-18) · OPEN 16:00 / START 16:20 · ¥1,500 · TicketDive 링크가 있는
    #    idolgenba portal-idol-f8e5a40d81 을 정본으로 유지하고, 가격·개장 시각·티켓 링크가 없는 idolwatch 행
    #    portal-idol-65558afdf4('Live Bar BK')를 뺀다.
    "portal-idol-65558afdf4",
    # ② BACK LUCK 19:35 — 공식 TicketDive https://ticketdive.com/event/BACKLUCK1230 (会場 心斎橋SHOVEL ·
    #    開場 19:20 / 開演 19:35 · うぃるめり！/むげんこんぜ/アクアリウム。/めろでぃらびっと · 주최 スクラムエンタテインメント).
    #    회장 정식명 '心斎橋Bigtwin Diner SHOVEL'(https://bigtwin-diner.com/SHOVEL/ · 西心斎橋2-4-17) · OPEN/START · ¥1,500〜 ·
    #    TicketDive 링크가 있는 idolgenba portal-idol-cbeabcc24a 를 정본으로 유지하고, 같은 내용을 '心斎橋SHOVEL' 로 줄여 받은
    #    TicketDive 행 portal-tick-b7f6335ec9 를 뺀다.
    "portal-tick-b7f6335ec9",
    # 2026-12-31 08:30 유키 새벽 전체 QA (접수 큐 128행 · 중간 ②) — 도쿄 12/31 地下 동일 공연 중복 11쌍 + 1/4 RUIDO 1쌍.
    #  회장 영문·일문 표기만 다른 같은 공연(같은 날·같은 제목·같은 시각)을 한 장으로 합친다. 남기는 쪽은 정보가 더 많은 쪽.
    # ① IDOL KYUN2 大晦日 Fes (12/31 11:20 秋葉原Galaxy) — TicketDive 정본 portal-tick-68e457095f 유지 → idolgenba 중복을 뺀다.
    "portal-idol-1475a36f7d",
    # ② 心臓爆発日和-2026FINAL- DAY.2 (12/31 11:30 Shibuya eggman) — LivePocket https://livepocket.jp/e/snbk2026final2
    #    OPEN 11:00 / START 11:30 · 공식 会場 shibuya eggman. 시각 있는 idolgenba portal-idol-500ddccff9 유지,
    #    시각 없는 idol_live 행 portal-idol-ad52489959 를 뺀다.
    "portal-idol-ad52489959",
    # ③ INFINITY LIVE presents『THANKYOU2026』 (12/31 11:45 渋谷Milkyway) — 시각·요금 있는 idolgenba portal-idol-d1dd763d93 유지,
    #    시각 없는 idol_live 행 portal-idol-91d21fd4a5 를 뺀다.
    "portal-idol-91d21fd4a5",
    # ④ 12/31(木) RAViDAVi単独ライブ (13:00 大塚FUTURE:) — 공식 TicketDive https://ticketdive.com/event/2026LASTTAHNKYOU_RAViDAVi
    #    (OPEN 12:30 / START 13:00 · 優先 ¥4,000 / 通常 ¥0 +1D). TicketDive 행 portal-tick-7cc7ef79f7 유지,
    #    같은 공연을 다른 제목으로 받은 Eventernote portal-even-427088b745('大晦日フリーライブ') 와 idolgenba
    #    portal-idol-e0824e11ee 를 뺀다.
    "portal-even-427088b745",
    "portal-idol-e0824e11ee",
    # ⑤ PRIMAL GLOW 忘年会 (12/31 15:30 CLUB F# KANDA) — 시각·요금 있는 idolgenba portal-idol-00e74c1b61 유지,
    #    시각 없는 idol_live 행 portal-idol-998f5e02fa 를 뺀다.
    "portal-idol-998f5e02fa",
    # ⑥ シュレーディンガーの犬 6th anniversary LIVE『Metaphysics』 (12/31 16:00 渋谷ストリームホール) —
    #    공식 TicketDive https://ticketdive.com/event/Metaphysics: 開場 15:00 / 開演 16:00 · 出演 シュレーディンガーの犬.
    #    공식 제목·출연진이 맞는 Eventernote portal-even-6590e89c2c 유지(제목·링크 보강), 出演을 シンデレラ宣言！ 하나로 잘못 받은
    #    idolgenba 행 portal-idol-a0b5c278c6 을 뺀다.
    "portal-idol-a0b5c278c6",
    # ⑦ ゆふ年くる年2026→2027 (12/31 18:30 LOFT HEAVEN) — 공식 LivePocket https://livepocket.jp/e/20261231yuhu
    #    (OPEN 18:00 / START 18:30 · ¥4,800〜). LivePocket 행 portal-live-8ab5962925 유지, 시각·요금 없는 idolgenba
    #    portal-idol-90651c7f11 를 뺀다.
    "portal-idol-90651c7f11",
    # ⑧ アルテミスの翼 リリイベ (12/31 14:30 ヴィレッジヴァンガード 渋谷本店) — 시각·그룹명이 있는 portal-idol-1a3c9d998b 유지,
    #    시각 없이 제목 'リリイベ' 만 있는 idolgenba 행 portal-idol-3994c96e60 을 뺀다.
    "portal-idol-3994c96e60",
    # ⑨ 12/31(木)マギで！！年越さNight (23:00) — 공식 LivePocket https://livepocket.jp/e/m8u8m · 会場 パセラ上野公園前店.
    #    LivePocket 행 portal-live-01a4095fa4 유지, 회장을 '上野公園' 으로 잘못 받은 idolgenba 행 portal-idol-6fd124e2be 를 뺀다.
    "portal-idol-6fd124e2be",
    # ⑩ ユメぷりっ！COUNTDOWN LIVE (12/31 23:15 新宿ダンカラ) — 공식 TicketDive https://ticketdive.com/event/261231yumepri
    #    (OPEN 23:00 / START 23:15 · ¥700). TicketDive 행 portal-tick-3c5bff8733 유지, Eventernote 행 portal-even-fc23b2ca23 을 뺀다.
    "portal-even-fc23b2ca23",
    # ⑪ UtaGe!カウントダウンライブ 26-27 (12/31 23:30 Spotify O-WEST) — 시각·요금·출연진 있는 idolgenba portal-idol-4891134421 유지,
    #    시각 없이 회장이 '東京都渋谷区 / Spotify O-WEST' 인 idol_live 행 portal-idol-754baaa077 을 뺀다.
    "portal-idol-754baaa077",
    # ⑫ 1/4 ルイード天国 新年SP～ひ・つ・じ ですよ！～ (2027-01-04 19:20 大阪ルイード) — 공식 TIGET https://tiget.net/events/544466
    #    (OPEN 19:00 / START 19:20 · ADV ¥3,000 / DOOR ¥3,500 +1D). 시각 있는 idolgenba portal-idol-ef2e7333c3 유지,
    #    시각 없는 idol_live 행 portal-idol-5eb750ecc7 을 뺀다.
    "portal-idol-5eb750ecc7",
    # 2026-12-31 아카네 4시간 QA Part C (접수 큐 132행 · P0) — CreAto 출연진 오기.
    # 12/31 auto-creato-22347 은 제목이 'SCRAMBLE SMILE大晦日31ライブ2026'(11:30 별개 공연 portal-idol-a3a038bcd2 · TIGET 545028)인데
    # 실제 15:00/15:30 恵比寿CreAto 공식은 https://www.creato.bz/schedule/events/index.html?r=22347 「Hey!Mommy!大晦日31ライブ2026」
    # (Hey!Mommy! / オープニングアクト：BLUE DAYS CLUB · 前売 ¥1,000 / 当日 ¥2,000 +1D ¥700 · TIGET 545223).
    # 공식 제목·출연진이 맞는 portal-idol-d7800d8896 을 정본으로 유지하고 제목이 틀린 auto-creato-22347 을 뺀다
    # (가격·TIGET 링크는 EVENT_FIELD_PATCHES 로 옮긴다).
    "auto-creato-22347",
    # 2026-12-31 아카네 QA Part C P0 — 나고야 행사 오기: 자동 수집 portal-idol-d7dfe0e74d(IDOL♡PARTY · NAGOYA JAMIN · START 16:20 — 시각 오기)를 빼고
    # 공식 TicketDive https://ticketdive.com/event/ip0103 (『IDOL♡PARTY』 · NAGOYA JAMMIN' · OPEN 12:30 / START 12:50) 기준으로
    # 제목·회장·가격·출연 17팀을 EVENT_FIELD_PATCHES 로 보강한 수동 보강 행 portal-idol-744ddef877 을 정본으로 유지한다.
    "portal-idol-d7dfe0e74d",
    # 2026-12-31 자동싱크(11:02)로 TIGET 에서 새로 들어온 COLORFUL FESTA COUNTDOWN 26→27 이 idolgenba 행과 중복 —
    # 공식 TIGET 530691(주최 カラフルプロモーション · 会場 KuRaGe 心斎橋ライブハウス · 大阪市中央区東心斎橋1丁目13-3 5階 ·
    # OPEN 21:30 / START 22:00 · 出演 6팀 永遠のセツナ/&youth!/Serenade/MellBell/ろる/雷華ｰRAIKAｰ)이 정본.
    # idolgenba https://idolgenba.com/events/844bac6a-4aac-4246-92af-e72abe863523 은 같은 공연(같은 주최·시각·라인업)인데
    # 会場을 '梅田 BANGBOO' 로 잘못 받았다 → portal-idol-8175806504 를 뺀다(portal-tige-c5e020dd9f 유지).
    "portal-idol-8175806504",
    # 2026-12-31 T-373 「제외 추천 공연」 잔존 — 1/22 夢喰NEON FINAL LIVE 2행 중복(구회장).
    #  공식 사이트 2026-12-06 「開催会場変更のお知らせ」https://yumekuineon-official.com/2026/12/06/1978/ :
    #   豊洲PIT → 立川ステージガーデン 으로 회장 변경(일정 불변). 구회장 티켓 행 portal-live-f9d4b2e494(豊洲PIT · 추첨 판매 종료)를 빼고
    #   立川ステージガーデン 행 portal-live-a9ecd10198(공식 새 티켓 https://livepocket.jp/e/yumekuifinal_2 · OPEN 16:00 / START 17:00)을 정본으로 유지.
    "portal-live-f9d4b2e494",
    # 2027-01-01 P1 — 외부 확정 404 1건 정리. 「IDOL JAPAN」(portal-idol-936172a272 · 1/1 26:55 YOKOHAMA COAST garage+ · メモワールパルファム)의
    #  출처 https://idolgenba.com/events/f2ad8a24-8ee5-4363-babd-aeaed54cda1d 가 HTTP 404.
    #  같은 공연(IDOL LIVE JAPAN 年越しSP · 12/31 18:20~1/1 05:00 · メモワールパルファム 출연 02:55~03:15)이 자정을 넘겨 1/1 26:55 로
    #  하루 밀려 다시 들어온 행이다 — idolgenba 도 1/1 페이지(6756a93f…)를 12/31 本페이지(a877708b…)로 308 리다이렉트로 합쳤다.
    #  이 중복 행을 빼고, 12/31 本편 portal-idol-4ab6803cd1(같은 a877708b 페이지 · 200)을 정본으로 둔다.
    "portal-idol-936172a272",
    # 2027-01-01 12:10 JST 후속 — 같은 공연의 1/1 행 portal-idol-c644b32331 이 아직 D-DAY 카드로 남아 있었다
    #  (시작 시각 없음 → 종료 추정 endAt 2027-01-02T00:30). detailUrl https://idolgenba.com/events/6756a93f-8b25-4a36-84f3-b9fd27c9c565 은
    #  308 → https://idolgenba.com/events/a877708b-2ae1-4ac7-8e95-22e419d5e95b 「IDOL LIVE JAPAN 年越しSP（2026年12月31日(木) YOKOHAMA COAST garage+）」 = 12/31 本편과 같은 페이지.
    #  같은 공연 TIGET https://tiget.net/events/547301 (200) 은 12/31 18:20~1/1 05:00 에 이미 끝났고, 12/31 本편(portal-idol-4ab6803cd1)은 종료 시각 기준으로 이미 빠졌다 → 1/1 중복 행을 뺀다.
    "portal-idol-c644b32331",
    # 2027-01-01 15:20 JST 신뢰도 수리 — idol-live.net(아이돌 라이브 포털)의 날짜 오기가 心斎橋BIGCAT 1/1 행 3장으로 들어왔다.
    #  BIGCAT 공식 스케줄 https://bigcat-live.com/ 에는 1/1(元日) 공연이 없다(1월 첫 공연은 1/3).
    #  ① portal-idol-27ad3ec292 「村山彩希」 (idol_live 111709 → 공식 페이지 https://www.sound-c.co.jp/schedule/detail/10948/):
    #    실제는 2027-01-06(水) 心斎橋BIGCAT 「村山彩希 5th Fan Meeting」 1部 OPEN 13:00/START 14:00 · 2部 OPEN 16:30/START 17:00.
    #  ② portal-idol-b31665e0e1 「夢喰NEON」 (idol_live 111710 → https://yumekuineon-official.com/live/yumekuineonfinal_live/):
    #    실제는 2027-01-07(木) 心斎橋BIGCAT 「夢喰NEON FINAL LIVE TOUR」 (1部 13:00/13:45 · 2部 17:30/18:15) — 1/7 공식 LivePocket 행 2장이 이미 정본.
    #  ③ portal-idol-e2585e615b 「鳴ル神」 (idol_live 111711 → https://ticketdive.com/event/narukami-2nd-anniversary-tenkataihei):
    #    실제는 2027-01-25(月) 心斎橋BIGCAT 「鳴ル神 二周年単独公演『天下泰平』」 OPEN 19:00/START 19:30.
    #  → 1/1 빈 시간 카드로 남기지 않고 뺀다(공식 BIGCAT 에 1/1 공연 없음).
    "portal-idol-27ad3ec292",
    "portal-idol-b31665e0e1",
    "portal-idol-e2585e615b",
    # 2027-01-01 15:20 JST — 「松山あおい「あけおね2027」」 중복 1쌍.
    #  공식 松山あおい http://aoi-15days.com/live.html : 2027年1月1日(金)深夜〜1月2日(土)早朝 · 秋葉原ハンドレッド7 · 予約→TIGET 547715.
    #  TIGET 행 portal-tige-636d4f9d4d(START 23:55 · EVENT_FIELD_PATCHES로 OPEN 23:30/START 23:55 보강)이 정본,
    #  같은 공연을 제목만 다르게 받고 시각이 빈 idolgenba 행 portal-idol-e0e68e83a5 을 뺀다.
    "portal-idol-e0e68e83a5",
    # 2027-01-01 D-1~D-3 빈 시각 보강 — 같은 공연을 포털별·그룹별 페이지로 따로 받은 중복 행 8장 정리.
    #  ① portal-idol-0824004cc9 「RURU:MERRY 出演」 @中野坂上 · portal-idol-c0162144ae 「WONDARIA 出演」 @中野坂上 (idolgenba, 시각 없음):
    #    같은 공연의 TIGET 행 portal-tige-3a4d3b250d 「『アイドル放課後プロジェクト』中野坂上☆新春ライブ絵巻編」 @S.U.B TOKYO (TIGET 550778 · 開場12:30/開演13:00)이 정본.
    #    RURU:MERRY 공식 TimeTree https://timetr.ee/p/guratama1/3107431212911323360 · WONDARIA 공식 TimeTree https://timetr.ee/p/wondaria_schedule/3106003731022271718 둘 다
    #    公演名「アイドル放課後プロジェクト」· 開場12:30/開演13:00 · 会場 S.U.BTOKYO · 티켓 https://tiget.net/events/550778 로 같은 공연 확인.
    "portal-idol-0824004cc9",
    "portal-idol-c0162144ae",
    #  ② portal-idol-a35d9a70a7 「花衣結羽 生誕ライブ」 @日暮里ネコシアター (idolgenba · ミライサガシ 공식 TimeTree) 는
    #    TIGET 행 portal-tige-47752f50dd 「ミライサガシ～MIRAISAGASHI～ 花衣 結羽 生誕祭ライブ」 (TIGET 545336 · 開場11:00/開演12:00) 과 같은 공연(같은 날·회장·출연 ミライサガシ · SMiLE DROP).
    "portal-idol-a35d9a70a7",
    #  ③ portal-idol-67ebe8b5cc 「LuvHz 出演」 @LIVE HOUSE KuRaGe (idolgenba feaeea8f… 페이지 현재 제목 「LuvHz 午後5時のお茶会 Vol.65」 19:30開場/19:50開演) 는
    #    TIGET 행 portal-tige-74d0e3f32f 「LuvHz Pre.午後5時のお茶会 Vol.65」 (TIGET 551244 · 開場19:30/開演19:50) 과 같은 공연.
    "portal-idol-67ebe8b5cc",
    #  ④ portal-idol-741622f1fc 「ENVY PARANOID 出演」 @心斎橋Live House ANIMA 는
    #    portal-idol-13b138f1ac 「IDOORLOVES -NEW YEAR PARTY-」 (心斎橋SUNHALL · START 16:30 · LivePocket 270104id) 과 같은 공연 —
    #    SUNHALL 공식 https://sunhall.jp/events/event/on/2027/01/ 「会場：SUNHALL/Live House ANIMA 開場 16:00 / 開演 16:30」 · 출연에 ENVY PARANOID (LivePocket 판매 https://livepocket.jp/p/topathlete).
    "portal-idol-741622f1fc",
    #  ⑤ portal-idol-af890f836a 「AMERICAMURA DROP NEW YEAR PARTY」 @アメリカ村 DROP (idolgenba) 는
    #    자동 수집 auto-clubdrop-58566 「NEW YEAR, MORE Jäger!」 (DROP 공식 https://www.clubdrop.jp/schedule/detail/58566 · TicketDive newyeardrop2027) 과 같은 공연
    #    (같은 날·회장·라인업 THE GAME SHOP / Cats Rule The World / 羅刹 / MAGMAZ / ENVY PARANOID / ODMR). 시각은 auto 행을 EVENT_FIELD_PATCHES 로 16:30/17:00 보정.
    "portal-idol-af890f836a",
    #  ⑥ portal-idol-c14ce01e7d 「おのまとペッペ共和国 出演」 @秋葉原ZEST 는
    #    portal-idol-b7616ee3b1 「Bety定期公演 BLT vol.55」 (OPEN 18:30/START 19:20 · 出演 Bety/病みエンジェル/葉山千乃/月城みつき) 과 같은 공연 —
    #    おのまとペッペ共和国 공식 X https://x.com/pepeonomato/status/2135680574887244065 「1/4(月)『Bety定期公演 BLT vol.55』📍秋葉原ZEST」 · Bety 공식 X https://x.com/Bety_info/status/2135677266751541326.
    "portal-idol-c14ce01e7d",
    #  ⑦ portal-idol-ec06491a83 「グミグループ新年会ライブ」 @新宿HEAD POWER 는
    #    portal-idol-ce2ffceb9d 「新年会2027」 (START 19:50 · idol_live 110520) 과 같은 공연 — IDOL Watch https://idolwatch.jp/event/197541
    #    「1/4 19:30開場 19:50開演 新宿HEAD POWER · 出演 RUN WiTH YOU / LOVE SPEARS / pu☆chi / mi☆mi」 (LOVE SPEARS 공식 블로그 1/4 ②グミグループ新年会ライブ2027).
    "portal-idol-ec06491a83",
    # 2027-01-01 16:55 JST 세나님 팀원 확인 후속(1/2 빈 시각 11장) — 같은 공연 3장 추가 정리.
    #  ⑧ portal-idol-06deb04329 「アイドル放課後プロジェクト 中野坂上☆新春ライブ絵巻編」 @中野坂上S.U.B TOKYO (idolgenba):
    #    #1·#6 과 같은 공연(TIGET 550778 · 開場12:30/開演13:00). S.U.B TOKYO 1/2 카드 4장(TIGET 550778 · 0824004cc9 · c0162144ae · 06deb04329)을
    #    공식 TIGET 행 portal-tige-3a4d3b250d 1장으로 통합한다(RURU:MERRY 공식 TimeTree https://timetr.ee/p/guratama1/3107431212911323360 🎤18:05-18:35 📸18:45-19:45 → CLOSE 19:45 보강).
    "portal-idol-06deb04329",
    #  ⑨ portal-idol-69390c5e24 「ROOKEY♡ROOKEYSのメチャパナライブ!!!!!!♡」 @渋谷DAIA (idolgenba · 시각 없음 → TicketDive 로 11:00/11:30 확인):
    #    같은 공연 TicketDive 행 portal-tick-14ed196285 「(2026→2027)/1/2(土) 「体験版！ROOKEY♡ROOKEYS」」 (公演日時 2027/1/2(土) 開場11:00/開演11:30 · OPEN11:00/START11:30)이 정본.
    "portal-idol-69390c5e24",
    #  ⑩ portal-idol-54335966b3 「リリイベ」 @VILLAGE VANGUARD Shibuya Main Store (idolgenba · 시각 없음 → アルテミス 공식 TimeTree 로 15:40/16:00 확인):
    #    같은 공연 portal-idol-ee898873d9 「アルテミスの翼 リリイベ」 @ヴィレッジヴァンガード 渋谷本店 (idol_live · 16:00) 이 정본(OPEN 15:40/START 16:00 로 보강).
    "portal-idol-54335966b3",
)
DUPLICATE_EVENT_DROP_SET = frozenset(DUPLICATE_EVENT_DROP_IDS)
# 2026-12-31 아카네 4시간 QA Part C (접수 큐 132행 · P0) — 입장권이 아닌 카드 3장.
# LivePocket 공식 페이지 본문으로 확인한 모금·入場特典企划(무료 응모)이라 공연 카드로 세우지 않는다.
#  · portal-live-860d19ed78: CUTIE STREET桜庭遥花さん生誕祭2027 お祝い企画カンパ(第3期) https://livepocket.jp/e/sakuramoti3
#    「ファンコミュニティ有志による生誕企画に関するカンパのページ」 — 공연 입장권 아님.
#  · portal-live-61a3390a83: 1/1(元日)ブレーメントトカルチョ https://livepocket.jp/e/bmo20270101
#    「推しと迎春！NEW YEAR LIVE 2027」(portal-idol-0ac4898c3a · 1/1 17:30 duo MUSIC EXCHANGE) 出演 Brave Mental Orchestra 의
#    入場特典企划(¥0 アンケート/トトカルチョ) — 별도 공연 아님(정본 카드 안의企划).
#  · portal-live-eee105b3cd: SWEET STEADY 奥田彩友生誕祭2027 カンパ募集 https://livepocket.jp/e/vrp09 — 会場 未定 · カンパ(1口¥1,000) 아님.
NON_ADMISSION_DROP_IDS = frozenset({
    "portal-live-860d19ed78",
    "portal-live-61a3390a83",
    "portal-live-eee105b3cd",
    # 2026-12-31 T-373 「제외 추천 공연」 잔존 — portal-live-0c63f61d76 「123ワンマンフラスタ企画」(1/23 下北沢シャングリラ).
    #  LivePocket https://livepocket.jp/e/5dsfb 본문: 1/23「１２３ キュニコ１歳祭」의 バルーンフラスタ(화환) 설치 カンパ 1口¥1,000 모금 페이지 —
    #  입장권 아님. 실제 공연 123 キュニコ1歳祭는 별도 행(auto-shangrila-9874)으로 유지.
    "portal-live-0c63f61d76",
    # 2027-01-01 D-1~D-3 빈 시각 보강 — portal-tige-a252ec5abb 「花衣 結羽 生誕祭応援プロジェクト」 (TIGET 539111 · 2027-01-03 日暮里ネコシアター).
    #  TIGET 본문: 花衣結羽(ミライサガシ) 생일 축하 스탠드플라워·케이크·꽃다발 등 応援 프로젝트 — 支援コース 3,000/5,000/10,000/20,000円,
    #  리턴은 前物販 전달 또는 郵送(비참가자는 우편 발송)·「生誕祭終了後以降にお届け」 = 입장권 아님(같은 生誕祭 공연 정본은 portal-tige-47752f50dd TIGET 545336).
    "portal-tige-a252ec5abb",
})
# 재발 방지 — LivePocket 에서 다시 수집돼도 입장권이 아닌 카드(生誕カンパ·入場特典企划)를 공연으로 올리지 않는다.
NON_ADMISSION_TITLE_RE = re.compile(
    r"(カンパ|募金|寄付|トトカルチョ|入場特典企画|お祝い企画)")
NON_ADMISSION_VENUE_RE = re.compile(r"^(未定|オンライン|配信)$")


def is_non_admission_event(ev: dict) -> bool:
    """입장권이 아닌 모금·응모·특전企划 카드인가(LivePocket 상세 문구 근거)."""
    if not isinstance(ev, dict):
        return False
    eid = str(ev.get("id") or "")
    if eid in NON_ADMISSION_DROP_IDS:
        return True
    detail = str(ev.get("detailUrl") or "")
    if "livepocket.jp/e/" not in detail:
        return False
    title = " ".join(str(ev.get(k) or "") for k in ("artist", "title", "artistJa"))
    if NON_ADMISSION_TITLE_RE.search(title):
        return True
    venue = str(ev.get("venue") or ev.get("venueJa") or "").strip()
    if venue and NON_ADMISSION_VENUE_RE.match(venue) and "カンパ" in title:
        return True
    return False


def drop_non_admission_events(events: list):
    """입장권이 아닌 카드(모금·응모·특전企划)를 공개 산출물에서 뺀다 → (kept, dropped)."""
    kept, dropped = [], 0
    for ev in events or []:
        if is_non_admission_event(ev):
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


def is_notice_event(ev: dict) -> bool:
    """공연이 아니라 휴업·휴관·운영 안내문 카드인가(제목 기준)."""
    if not isinstance(ev, dict):
        return False
    for key in ("artist", "artistJa", "title", "name"):
        if is_notice_event_title(ev.get(key)):
            return True
    return False


def drop_notice_events(events: list):
    """휴업·휴관·운영 안내문이 공연 제목으로 들어온 카드를 뺀다 → (kept, dropped).

    2027-01-01 SHIBUYA DESEO '1月1日～3日までは休業…' 오수집 재발 방지 — 어느 경로(라이브하우스 자동 수집·
    포털 캐시·스냅샷·수동)에서 들어와도 공개 산출물 직전에 한 번 더 거른다.
    """
    kept, dropped = [], 0
    for ev in events or []:
        if is_notice_event(ev):
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


# ── 중복 공연 자동 정리 (2026-12-31 유키 QA ②) — 회장 영문·일문 표기만 다른 같은 공연.
# 같은 날짜 + 같은 정규화 제목 + 같은 회장(별칭 매핑) + 시작 시각이 같거나 한쪽만 비어 있으면 같은 공연으로 보고 한 장만 남긴다.
# 회장 표기 별칭 — 공식 표기(日文·英文·약어)가 달라도 같은 회장임을 아는 것만 적는다(추측 금지).
VENUE_ALIAS_GROUPS = (
    ("akihabara-galaxy", ("秋葉原Galaxy", "秋葉原GALAXY", "Akihabara CafeBar & EventSpace Galaxy", "Akihabara CafeBar&EventSpace Galaxy", "CafeBar & EventSpace Galaxy")),
    ("shibuya-eggman", ("渋谷eggman", "渋谷 eggman", "Shibuya eggman", "SHIBUYA eggman")),
    ("shibuya-milkyway", ("渋谷Milkyway", "Shibuya Milkyway", "SHIBUYA MILKYWAY")),
    ("otsuka-future", ("大塚FUTURE:", "大塚FUTURE", "OtsukaFUTURE:", "Otsuka FUTURE:", "OtsukaFUTURE")),
    ("kanda-club-fsharp", ("CLUB F# KANDA", "神田CLUB F#", "神田 CLUB F#", "CLUB F# 神田")),
    ("shibuya-loft-heaven", ("渋谷LOFT HEAVEN", "LOFT HEAVEN", "ロフトヘヴン", "渋谷ロフトヘヴン")),
    ("shinjuku-dankara", ("新宿ダンカラ（歌舞伎町）", "新宿ダンカラ", "DANCE&KAROKE ダンカラ", "DANCE&KAROKEダンカラ", "ダンカラ")),
    ("spotify-o-west", ("Spotify O-WEST", "O-WEST", "渋谷O-WEST")),
    ("osaka-ruido", ("大阪ルイード", "OSAKA RUIDO", "Osaka RUIDO", "ルイード大阪")),
    ("village-vanguard-shibuya", ("ヴィレッジヴァンガード 渋谷本店", "VILLAGE VANGUARD Shibuya Main Store", "ヴィレッジヴァンガード渋谷本店")),
    ("shibuya-stream-hall", ("渋谷ストリームホール", "渋谷ストリーム ホール", "SHIBUYA STREAM HALL", "渋谷ストリームホール(SHIBUYA STREAM HALL)")),
    ("twinbox-akihabara", ("秋葉原TwinBox AKIHABARA", "TwinBox AKIHABARA", "TwinBoxAKIHABARA")),
    ("pasela-ueno", ("パセラ上野公園前店", "パセラリゾーツ上野公園前店")),
    ("clubasia", ("渋谷clubasia", "clubasia(クラブエイジア)", "club asia", "CLUB ASIA")),
    ("duo-music-exchange", ("渋谷duo MUSIC EXCHANGE", "duo MUSIC EXCHANGE")),
)
_VENUE_ALIAS_LOOKUP = []
for _canon, _variants in VENUE_ALIAS_GROUPS:
    for _v in _variants:
        _VENUE_ALIAS_LOOKUP.append((re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff]", "", _v.lower()), _canon))
_VENUE_ALIAS_LOOKUP.sort(key=lambda kv: len(kv[0]), reverse=True)


def venue_alias_key(venue) -> str:
    """회장 표기(영문·일문·약어) → 같은 회장 별칭 키. 모르는 회장이면 정규화한 원문을 그대로 돌려준다."""
    raw = str(venue or "").strip()
    if not raw:
        return ""
    key = re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff]", "", raw.lower())
    for vk, canon in _VENUE_ALIAS_LOOKUP:
        if vk and vk in key:
            return "alias:" + canon
    return key


def _alias_title_key(ev: dict) -> str:
    title = str(ev.get("artist") or ev.get("title") or ev.get("artistJa") or "").strip()
    if not title:
        return ""
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff]", "", title.lower())


def _alias_dup_richness(ev: dict) -> tuple:
    """같은 공연 두 장 중 남길 쪽 — 공식 티켓 링크·시각·요금·출연진·상세 링크가 많은 쪽."""
    links = ev.get("ticketLinks") or []
    ticket_hosts = sum(1 for x in links if isinstance(x, dict) and re.search(r"ticketdive|tiget|livepocket|t-dv\.com", str(x.get("url") or "")))
    detail = str(ev.get("detailUrl") or "")
    detail_official = 1 if re.search(r"ticketdive|tiget|livepocket|t-dv\.com", detail) else 0
    return (
        ticket_hosts, detail_official,
        1 if ev.get("t1Verified") else 0,
        1 if str(ev.get("startTime") or ev.get("t0") or "").strip() else 0,
        1 if str(ev.get("price") or "").strip() else 0,
        len(ev.get("lineup") or []),
        len(str(ev.get("detailUrl") or "")),
    )


def dedupe_alias_duplicate_events(events: list):
    """같은 날짜·같은 제목·같은 회장(영문/일문 별칭 포함)·호환 시각의 중복 공연을 한 장만 남긴다.

    반환: (남긴 목록, 뺀 id 목록). 시각이 둘 다 있고 다른 것끼리는 다른 회차로 보고 둘 다 둔다.
    """
    groups = {}
    for ev in events or []:
        if not isinstance(ev, dict) or not ev.get("id"):
            continue
        title = _alias_title_key(ev)
        venue = venue_alias_key(ev.get("venue") or ev.get("venueJa") or "")
        start = str(ev.get("start") or "")
        if not title or not venue or not start or str(ev.get("end") or start) != start:
            continue
        t0 = str(ev.get("startTime") or ev.get("t0") or "").strip()
        groups.setdefault((start, title, venue), []).append((ev, t0))
    drop_ids = set()
    for key, items in groups.items():
        if len(items) < 2:
            continue
        times = {t0 for _ev, t0 in items if t0}
        if len(times) >= 2:
            continue
        best = max((ev for ev, _t0 in items), key=lambda e: (_alias_dup_richness(e), str(e.get("id") or "")))
        for ev, _t0 in items:
            if ev is not best:
                drop_ids.add(str(ev.get("id")))
    if not drop_ids:
        return list(events or []), []
    kept = [ev for ev in events if not (isinstance(ev, dict) and str(ev.get("id") or "") in drop_ids)]
    return kept, sorted(drop_ids)


DROPPED_EVENT_IDS = MANUAL_DROP_EVENT_IDS | DUPLICATE_EVENT_DROP_SET | NON_ADMISSION_DROP_IDS



def drop_duplicate_events(events: list):
    """중복 쌍의 불필요한 쪽(DUPLICATE_EVENT_DROP_IDS)·수동 제외 id(MANUAL_DROP_EVENT_IDS)를 빼고
    (남긴 목록, 뺀 수)를 돌려준다."""
    kept, dropped = [], 0
    for ev in events or []:
        if isinstance(ev, dict) and ev.get("id") in DROPPED_EVENT_IDS:
            dropped += 1
            continue
        kept.append(ev)
    return kept, dropped


def _curated_chika_index(curated: list) -> dict:
    idx = {}
    for ev in curated:
        if ev.get("cat") != "chika":
            continue
        for d in date_span(ev):
            idx.setdefault(d.isoformat(), []).append(ev)
    return idx


def curated_match(date_iso: str, title_norm: str, index: dict):
    """수동 일정과 같은 날·같은 이름(대표명 토큰 포함)이면 그 수동 일정 id. 아니면 None.

    숫자만인 토큰(연도·회차)과 2글자 이하는 이름 매칭에서 뺀다(예: '2027', 'in').
    """
    for ev in index.get(date_iso, []):
        artist = ev.get("artist") or ""
        primary = artist.split("(")[0].split("（")[0].strip() or artist
        tokens = [_norm_name(t) for t in re.split(r"[\s·,/]+", primary)]
        tokens.append(_norm_name(primary))
        for token in tokens:
            if len(token) >= 3 and not token.isdigit() and token in title_norm:
                return ev["id"]
    return None


def build_auto_events(entries: list, curated: list, today: datetime.date, now: datetime.datetime):
    """라이브하우스 달력 항목 → 지난 날·수동 일정과 겹치는 것·같은 날 같은 이름을 뺀 자동 일정."""
    index = _curated_chika_index(curated)
    seen = set()
    events = []
    dropped_past = 0
    dropped_curated = 0
    dropped_same = 0
    dropped_notice = 0
    for ent in entries:
        if is_notice_event_title(ent["title"]):
            dropped_notice += 1  # 휴업·휴관 안내문이 <span class="title"> 로 들어온 것(SHIBUYA DESEO 2027-01-01)
            continue
        title_norm = _norm_name(ent["title"])
        if not title_norm:
            continue
        if ent["date"] < today.isoformat():
            dropped_past += 1
            continue
        if curated_match(ent["date"], title_norm, index):
            dropped_curated += 1
            continue
        key = (ent["date"], title_norm, str(ent.get("startTime") or (ent.get("detail") or {}).get("startTime") or ""))
        if key in seen:
            dropped_same += 1
            continue
        seen.add(key)
        site = LIVEHOUSE_BY_KEY[ent["site"]]
        if _ROOM_NO.search(ent["title"]) or _ICS_TRACE.search(ent["title"]):
            dropped_same += 1
            continue
        day = datetime.date.fromisoformat(ent["date"])
        nxt = day + datetime.timedelta(days=1)
        region = site.get("region", "osaka")
        if region == "osaka":
            search = ("%s %s %s osaka %s"
                      % (ent["title"], site["venue"], site.get("area_ko", "아메무라"), day.isoformat())).lower()
        else:
            # 도쿄 등 다른 지역 라이브하우스 — 검색 문자열에 오사카가 섞이지 않게 지역 단어를 따로 적는다.
            search = ("%s %s %s %s %s"
                      % (ent["title"], site["venue"], site.get("area_ko", ""),
                         site.get("search_region", region), day.isoformat())).lower()
        ev = {
            "id": "auto-%s-%s" % (site["key"], ent["detailId"]),
            "cat": "chika",
            "catLabel": CAT_LABEL["chika"],
            "region": region,
            "regionLabel": site.get("region_label", "아메무라"),
            # 난바 연계(nook) 배지·숙소 빈방 연계 대상은 오사카 권역뿐이다(도쿄·고베 등은 False).
            "nook": region == "osaka",
            "auto": True,
            "sourceSite": site["key"],
            "detailUrl": ent["detailUrl"],
            "artist": ent["title"],
            "tour": site.get("auto_tour", "%s 공식 스케줄" % site["name"]),
            "venue": site["venue"],
            "start": day.isoformat(),
            "end": day.isoformat(),
            "dateLabel": "%d.%d.%d(%s)" % (day.year, day.month, day.day, DOW[day.weekday()]),
            "time": "공식 스케줄 확인",
            "ticketNote": AUTO_TICKET_NOTE_KO,
            "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": day.isoformat(), "checkout": nxt.isoformat(),
                     "nights": 1, "adults": 2},
            "searchQuery": site.get("search_query", LIVEHOUSE_QUERY),
            "search": search,
        }
        if site.get("venue_ja"):
            ev["venueJa"] = site["venue_ja"]
        if site.get("auto_tour_ja"):
            ev["tourJa"] = site["auto_tour_ja"]
        if region != "osaka":
            # VENUE_MASTER 에 주소가 없는 도쿄 회장은 회장명(일본어)으로 지도 검색하게 둔다.
            ev["venueQuery"] = site["name"]
        if ent.get("detail"):
            # 월 페이지에서 이미 출연진·시간·가격·티켓 링크를 파싱한 사이트(DESEO).
            _decorate_from_detail(ev, ent["detail"])
        events.append(ev)
    events.sort(key=lambda e: (e["start"], e["id"]))
    stats = {"dropped_past": dropped_past, "dropped_curated": dropped_curated,
             "dropped_same": dropped_same, "kept": len(events)}
    if dropped_notice:
        stats["dropped_notice"] = dropped_notice
    return events, stats


def collect_livehouse_auto(curated: list, today: datetime.date, now: datetime.datetime, prev_events=None):
    """라이브하우스 공식 달력 2곳 수집 → (auto_events, report). 실패해도 예외를 밖으로 내지 않는다."""
    last = max([datetime.date.fromisoformat(e["end"]) for e in curated] + [today])
    months = month_list(today, last)
    report = {"months": len(months), "pages_ok": 0, "pages_failed": 0, "entries": 0,
              "errors": [], "status": "ok"}
    entries = []
    report["skipped"] = []
    report["keyword_filtered"] = 0
    report["dropped_non_idol_band"] = 0
    # 페이지(회장×달)는 서로 독립이라 6스레드로 나눠 받는다 — 회장이 22곳(오사카 6+도쿄 16)으로 늘어
    # 순차 요청이 15분 job 예산을 잡아먹지 않게 한다. 회장(호스트)별 동시 3 이하로 제한한다.
    # 창 끝(months 마지막 달의 말일) — 단일 요청 사이트(pigoo)의 먼 미래 일정을 자른다.
    ly, lm = months[-1]
    ny, nm = (ly + 1, 1) if lm == 12 else (ly, lm + 1)
    window_end = (datetime.date(ny, nm, 1) - datetime.timedelta(days=1)).isoformat()
    tasks = []
    for site in LIVEHOUSES:
        if os.environ.get("IDOL_SRC_%s" % site["key"].upper(), "1").strip() == "0":
            report["skipped"].append(site["key"])
            continue
        if site.get("single_url"):
            # pigoo JSON API(AKIBAカルチャーズ劇場)처럼 월 구분 없이 전체 일정을 한 요청으로 주는 사이트.
            tasks.append((site, None, None, site["single_url"], False))
            continue
        for y, m in months:
            tasks.append((site, y, m, site["calendar_url"].format(year=y, month=m),
                          site.get("parser", "bassontop") == "bassontop"))

    def _fetch_page(task):
        site, y, m, url, expect = task
        parser = site.get("parser", "bassontop")
        try:
            with extra_sources.host_semaphore(url):
                text = fetch_livehouse_calendar(url, expect_data_date=expect)
                got = parse_livehouse_month(text, y, m, site, url)
                # LD&K 월 페이지는 10건씩 /page/N/ 로 이어진다 — 'Next' 링크를 따라 그 달 전체를 읽는다.
                if parser == "ldk":
                    nxt = _ldk_next_page(text, url)
                    pages = 1
                    while nxt and pages < 8 and nxt != url:
                        pages += 1
                        time.sleep(0.3)
                        t2 = fetch_livehouse_calendar(nxt, expect_data_date=False)
                        got.extend(parse_livehouse_month(t2, y, m, site, nxt))
                        nxt = _ldk_next_page(t2, nxt)
                time.sleep(0.4)  # 상대 사이트 부하 최소화(스레드마다 짧은 지연)
            if site.get("single_url"):
                got = [g for g in got if (g.get("date") or "") <= window_end]
            return site, y, m, got, None
        except Exception as exc:  # noqa: BLE001 - 사이트 구조 변경·타임아웃은 수집만 건너뛴다
            return site, y, m, None, exc

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_fetch_page, tasks))  # pool.map 은 입력 순서를 지킨다
    for site, y, m, got, exc in results:
        if exc is not None:
            if isinstance(exc, SourceError) and str(exc) == "http 404":
                # 아직 공개되지 않은 달 페이지(404) — 오류가 아니라 빈 달로 센다.
                report["pages_missing"] = report.get("pages_missing", 0) + 1
            else:
                report["pages_failed"] += 1
                ym_lbl = ("%04d-%02d" % (y, m)) if y else "single"
                report["errors"].append("%s %s %s" % (site["key"], ym_lbl, type(exc).__name__))
            continue
        if site.get("keyword_filter"):
            before = len(got)
            got = [g for g in got if has_idol_keyword({"artist": g["title"]})]
            report["keyword_filtered"] += before - len(got)
        before = len(got)
        got = [g for g in got if not extra_sources.is_non_idol_band_text(g.get("title") or "")]
        report["dropped_non_idol_band"] += before - len(got)
        report["pages_ok"] += 1
        entries.extend(got)
    report["entries"] = len(entries)
    if report["pages_ok"] == 0 or not entries:
        report["status"] = "failed"
        return [], report
    events, stats = build_auto_events(entries, curated, today, now)
    report.update(stats)
    dstats = attach_livehouse_details(events, prev_events,
                                      refresh=(os.environ.get("IDOL_DETAIL_REFRESH", "") == "1"))
    report.update(dstats)
    # 출연진(lineup)에 비아이돌 밴드 이름이 있으면 상세를 붙인 뒤 빠낸다.
    events, dropped_band = drop_non_idol_band_events(events)
    events, dropped_id = drop_duplicate_events(events)
    events, dropped_alias_id = dedupe_alias_duplicate_events(events)
    dropped_id += len(dropped_alias_id)
    report["dropped_non_idol_band"] = report.get("dropped_non_idol_band", 0) + dropped_band
    if dropped_id:
        report["dropped_duplicate"] = report.get("dropped_duplicate", 0) + dropped_id
    report["kept"] = len(events)
    return events, report


def load_auto_events() -> list:
    """직전에 저장된 자동 수집분(실패 시 대체용). 비아이돌 밴드 규칙·수동 제외 id 에 걸리는 이벤트는 뺀다."""
    try:
        doc = load_json(AUTO_EVENTS_PATH)
        events = [e for e in (doc.get("events") or []) if isinstance(e, dict) and e.get("id")]
        kept, _ = drop_non_idol_band_events(events)
        kept, _ = drop_owarai_only_venue_events(kept)
        kept, _ = drop_non_idol_venue_events(kept)
        kept, _ = drop_duplicate_events(kept)
        kept, _ = drop_notice_events(kept)  # 스냅샷에 남은 휴업·휴관 안내문 카드(2027-01-01 DESEO) 제거
        for e in kept:  # 스냅샷에 남은 안내문 출연진('詳細画像をご確認下さい。' 등)은 공개 산출물에서 뺀다.
            strip_placeholder_lineup(e)
        return kept
    except Exception:
        return []


def merge_events(curated: list, auto_events: list) -> list:
    """수동 일정을 먼저, 같은 날 자동 수집은 그 뒤에. 날짜 순."""
    merged = list(curated) + list(auto_events)
    merged.sort(key=lambda e: (e["start"], 1 if e.get("auto") else 0))
    return merged


# --------------------------------------------------------------------------- national portals

PORTAL_PATH = os.path.join(BASE, "data", "idol_portal_events.json")
PORTAL_SOURCES = {
    "idolgenba": "アイドル現場",
    "idol_live": "アイドルライブポータル",
    "idolwatch": "IDOL Watch",
    "idol_live_tokyo": "アイドルライブポータル 東京",
    "idolwatch_tokyo": "IDOL Watch 東京",
    "ticketdive": "TicketDive",
    "tiget": "TIGET",
    "gorilla": "GORILLA HALL OSAKA",
    "zepp_namba": "Zepp Namba",
    "zepp_bayside": "Zepp Osaka Bayside",
    "namba_hatch": "なんばHatch",
    "sunhall": "心斎橋SUNHALL",
    "esaka_muse": "ESAKA MUSE",
    "kyoto_muse": "KYOTO MUSE",
    "kobe_world": "神戸ワールド記念ホール",
    "livepocket": "LivePocket",
    "eventernote": "イベンターノート",
    "livefans": "LiveFans",
    # 무료 야외·인스토어 직접 수집 (2026-12-27)
    "tower_shibuya": "タワーレコード渋谷店",
    "riverplace": "湊町リバープレイス",
    "qs_abeno": "あべのキューズモール",
    "qs_morinomiya": "もりのみやキューズモールBASE",
}
# 포털 출처 표시용 한국어 출처명 (2026-12-27 세나님 지시 #107877) — "자동 수집" 문구 폐지,
# 기계 음차(아이돌라이브포타루·이벤타노토 등) 금지하고 사람이 읽는 이름을 쓴다.
PORTAL_SOURCES_KO = {
    "idolgenba": "아이돌 현장",
    "idol_live": "아이돌 라이브 포털",
    "idolwatch": "IDOL Watch",
    "idol_live_tokyo": "아이돌 라이브 포털 도쿄",
    "idolwatch_tokyo": "IDOL Watch 도쿄",
    "ticketdive": "TicketDive",
    "tiget": "TIGET",
    "gorilla": "GORILLA HALL OSAKA",
    "zepp_namba": "Zepp Namba",
    "zepp_bayside": "Zepp Osaka Bayside",
    "namba_hatch": "난바 Hatch",
    "sunhall": "신사이바시 SUNHALL",
    "esaka_muse": "ESAKA MUSE",
    "kyoto_muse": "KYOTO MUSE",
    "kobe_world": "고베 월드기념홀",
    "livepocket": "LivePocket",
    "eventernote": "이벤터노트",
    "livefans": "LiveFans",
    "tower_shibuya": "타워레코드 시부야점",
    "riverplace": "미나토마치 리버플레이스",
    "qs_abeno": "아베노 큐즈몰",
    "qs_morinomiya": "모리노미야 큐즈몰 BASE",
}
# 일본어 출처명(옛 포털 투어 문자열의 괄호 안 값) → 한국어 출처명 (옛 캐시 정리용).
_PORTAL_KO_BY_JA = {ja: PORTAL_SOURCES_KO.get(key, ja) for key, ja in PORTAL_SOURCES.items()}
# 14일(기본 포털 창)을 넘어 미리 모으는 소스 — 공식 회장 스케줄·티켓 플랫폼·티켓/공연 집계.
PORTAL_LONG_SOURCES = ("ticketdive", "tiget", "gorilla", "zepp_namba", "zepp_bayside",
                       "namba_hatch", "sunhall", "esaka_muse", "kyoto_muse", "kobe_world",
                       "livepocket", "eventernote", "livefans",
                       "tower_shibuya", "riverplace", "qs_abeno", "qs_morinomiya")
# 소스 정의를 새로 늘리면 예전 포털 캐시에는 이 키들이 없다 — 하나라도 빠진 캐시는 한 번 새로 수집한다.
# 2026-12-27 도쿄 2차 대확장: 무료 야외 4곳 + 도쿄 포털 2곳(idol_live_tokyo·idolwatch_tokyo) 추가.
PORTAL_REQUIRED_SOURCES = ("tower_shibuya", "riverplace", "qs_abeno", "qs_morinomiya",
                           "idol_live_tokyo", "idolwatch_tokyo")
_PORTAL_TICKET_DOMAINS = ("livepocket.jp", "ticketdive.com", "t-dv.com", "l-tike.com",
                          "tiget.net", "eplus.jp", "lawson", "zaiko.io")

_REGION_RULES = (
    ("kobe", re.compile(r"神戸|三宮|元町|灘区|六甲|ポートアイランド|芦屋|西宮|尼崎")),
    ("osaka", re.compile(r"大阪|梅田|心斎橋|難波|なんば|アメ村|アメリカ村|堺|天王寺|本町|中崎|江坂|北堀江|京セラ|枚方|東大阪|阿倍野|西九条|弁天町|福島|十三|淡路|大正|南堀江|日本橋|恵美須|EBISUBASHI|動物園前|天下茶屋|吹田|豊中|谷町|長堀|四ツ橋|淀屋橋|天満|扇町|ドーム前|守口|門真|八尾|高槻|茨木|寝屋川|交野|堺筋|心斎橋筋|OSAKA|FairyTales|ロフトプラスワン|なんば|日本橋|NAP|SUNHALL")),
    ("tokyo", re.compile(r"東京|渋谷|新宿|池袋|下北沢|秋葉原|上野|品川|代官山|中野|高円寺|吉祥寺|横浜|川崎|新横浜|有明|豊洲|恵比寿|目黒|六本木|赤坂|神田|水道橋|後楽園|立川|町田|八王子|関内|桜木町|大宮|柏|幕張|浅草|押上|大塚|五反田|神泉|末広町|日暮里|白金高輪|青山|表参道|四谷|新大久保|高田馬場|錦糸町|両国|北千住|赤羽|巣鴨|王子|目白|飯田橋|市ヶ谷|九段下|初台|幡ヶ谷|笹塚|経堂|豪徳寺|自由が丘|田園調布|蒲田|大森|平和島|"
                     r"(?i:shibuya|shinjuku|ikebukuro|akihabara|shimokitazawa|ebisu|gotanda|roppongi|meguro|shinagawa|ueno|nakano|koenji|kichijoji|yokohama|kawasaki|makuhari|tokyo|o-east|o-west|o-crest|o-nest|zirco|creato|deseo|re:?\s?voice|harevutai|twinbox|duo music exchange|selene|"
                     r"deepa|seata|vampkin|akiba|shangri|starlounge|star\s*lounge|hearts|marz|grit|goodman)")),
    ("other", re.compile(r"名古屋|栄|大須|今池|金山|福岡|博多|天神|札幌|仙台|京都|奈良|滋賀|和歌山")),
)
REGION_LABEL = {"osaka": "오사카", "kobe": "고베", "tokyo": "도쿄·요코하마", "other": "전국"}
PORTAL_TRANSIT = {
    "osaka": "🚇 막차·짐: 신사이바시·난바 막차 23:45~23:55 · 심야 특전회 땐 도보권 숙소 필수",
    "kobe": "🚇 막차·짐: 阪神·阪急で梅田·難波에서 약 30분 · 종연 후 三宮駅으로",
    "tokyo": "🚇 막차·짐: 수도권 공연 — 숙소로 돌아가는 마지막 전철 확인",
    "other": "🚇 막차·짐: 지방 공연 — 공연장 공식 교통 안내 확인",
}

_VENUE_CORE_RULES = (
    (re.compile(r"(アメリカ村|アメ村|아메리카무라)\s*drop|drop\s*\(ドロップ\)|clubdrop"), "drop"),
    (re.compile(r"(アメリカ村|アメ村|아메리카무라)\s*beyond|beyond-osaka"), "beyond"),
    (re.compile(r"varon"), "varon"),
    (re.compile(r"zeela"), "zeela"),
    (re.compile(r"vijon"), "vijon"),
    (re.compile(r"bangboo"), "bangboo"),
    (re.compile(r"fanj\s*twice|fanjtwice"), "fanjtwice"),
    (re.compile(r"esaka\s*muse|江坂\s*muse"), "esakamuse"),
    (re.compile(r"kyoto\s*muse"), "kyotomuse"),
    (re.compile(r"osaka\s*muse"), "osakamuse"),
    (re.compile(r"kyocera|京セラドーム|교세라돔"), "kyoceradome"),
    (re.compile(r"gorilla\s*hall"), "gorilla"),
    (re.compile(r"zepp\s*namba|zepp\s*なんば"), "zeppnamba"),
    (re.compile(r"zepp\s*(?:osaka\s*)?bayside|zepp大阪ベイサイド"), "zeppbayside"),
    (re.compile(r"なんば\s*hatch|難波\s*hatch"), "nambahatch"),
    (re.compile(r"sunhall|サンホール"), "sunhall"),
    (re.compile(r"ワールド記念ホール|world\s*memorial\s*hall"), "worldhall"),
    (re.compile(r"テレビ大阪|tv大阪|tv\s*오사카|tv-osaka"), "tvosaka"),
    (re.compile(r"amhall|am\s*hall|アムホール"), "amhall"),
    (re.compile(r"バナナホール|banana\s*hall"), "bananahall"),
    (re.compile(r"glion"), "glion"),
    (re.compile(r"大阪城(?:野外)?音楽堂"), "ongakudo"),
    (re.compile(r"kbs\s*ホール|kyoto\s*kbs"), "kbshall"),
    (re.compile(r"rocktown"), "rocktown"),
    (re.compile(r"odyssey"), "odyssey"),
    (re.compile(r"kurage|クラゲ"), "kurage"),
    (re.compile(r"pollux\s*theater|ポルックスシアター|ポルックス・シアター"), "polluxtheater"),
    (re.compile(r"red\s*carpet"), "redcarpet"),
    # 도쿄 라이브하우스 5곳 (2026-12-27) — 포털 표기(新宿Zirco Tokyo·池袋Re:Voice 등)와 회장명이 달라도 같은 공연으로 묶는다.
    (re.compile(r"zirco"), "zirco"),
    (re.compile(r"deseo|デセオ"), "deseo"),
    (re.compile(r"creato|クレアート"), "creato"),
    (re.compile(r"selene"), "selene"),
    (re.compile(r"リヴォイス|リボイス|re:?\s?voice|revoice"), "revoice"),
    # 도쿄 2차 대확장 11곳 (2026-12-27) — 포털 표기(下北沢シャングリラ·Star Lounge·大塚Hearts·新宿MARZ 등)와
    # 직수집 회장명이 달라도 같은 공연으로 묶는다.
    (re.compile(r"大塚deepa|otsuka\s*deepa|오츠카\s*deepa|deepa"), "deepa"),
    (re.compile(r"seata|시어타"), "seata"),
    (re.compile(r"vampkin|ヴァンプキン|뱀프킨"), "vampkin"),
    (re.compile(r"akibaカルチャーズ|カルチャーズ劇場|컬처즈|akibacultures"), "akibacultures"),
    (re.compile(r"シャングリラ|샹그리라|샨구리라|shan-?gri-?la|shangri"), "shangrila"),
    (re.compile(r"star\s*lounge|スターラウンジ|스타\s*라운지|starlounge"), "starlounge"),
    (re.compile(r"hearts\s*next|ハーツネクスト|heartsnext"), "heartsnext"),
    (re.compile(r"hearts\s*[+＋]|ハーツプラス|heartsplus"), "heartsplus"),
    (re.compile(r"新宿\s*marz|\bmarz\b|マーズ"), "marz"),
    (re.compile(r"grit\s*(?:at)?\s*shibuya|grit-live|그릿"), "grit"),
    (re.compile(r"goodman|グッドマン|굿맨"), "goodman"),
    # 무료 야외·인스토어 직접 수집 (2026-12-27) — 출처마다 다른 표기("あべのキューズモール 3Fスカイコート" 등)를 묶는다.
    (re.compile(r"タワーレコード渋谷|tower\s*records?\s*shibuya"), "towershibuya"),
    (re.compile(r"あべの.*キューズモール|abeno.*qs"), "qsabeno"),
    (re.compile(r"もりのみや.*キューズモール|キューズモール\s*base"), "qsmorinomiya"),
    (re.compile(r"湊町リバープレイス|リバープレイス"), "riverplace"),
)


def classify_region(text: str) -> str:
    t = text or ""
    for region, rx in _REGION_RULES:
        if rx.search(t):
            return region
    return "other"


def _venue_key(venue: str) -> str:
    """날짜+회장+공연명 중복 비교용 회장 정규화 키 (출처마다 표기가 달라도 같은 회장으로 묶는다)."""
    s = unicodedata.normalize("NFKC", venue or "").lower()
    for rx, rep in _VENUE_CORE_RULES:
        if rx.search(s):
            return rep
    s = re.sub(r"（.*?）|\(.*?\)", "", s)
    s = re.sub(r"アメリカ村|アメ村|아메리카무라|心斎橋|신사이바시|梅田|우메다|北堀江|기타호리에|なんば|난바|大阪府|大阪市|大阪|東京都|東京|神奈川県|神奈川|兵庫県|兵庫|京都府|京都", "", s)
    return re.sub(r"[^0-9a-zぁ-んァ-ヶ一-龥가-힣]+", "", s)


def _portal_enabled(name: str) -> bool:
    return os.environ.get("IDOL_PORTAL_%s" % name.upper(), "1").strip() != "0"


def portal_long_horizon_days(today: datetime.date) -> int:
    """전국 포털 '긴 창' 일수 — 이번 달 + 다음 2개월 말일까지(최소 45일).

    Eventernote 오사카 월 검색을 이번 달·다음 2개월로 읽고, LivePocket·회장 스케줄도 같은 창을 쓴다.
    (예: 2026-12-25 → 2027-02-28, 65일)
    """
    y, m = today.year, today.month
    for _ in range(2):
        m += 1
        if m == 13:
            y, m = y + 1, 1
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    last_day = datetime.date(ny, nm, 1) - datetime.timedelta(days=1)
    return max(45, (last_day - today).days)


def _http_get_text(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.getcode() != 200:
            raise SourceError("http %s" % resp.getcode())
        return resp.read().decode("utf-8", "replace")


def _lines(fragment: str) -> list:
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fragment or "", flags=re.S)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"<[^>]+>", "\n", s)
    return [re.sub(r"\s+", " ", html.unescape(x)).strip() for x in s.split("\n") if x.strip()]


def _ticket_links_from(fragment: str) -> list:
    out = []
    seen = set()
    for h in re.findall(r'href="([^"]+)"', fragment or ""):
        h = html.unescape(h).strip()
        if not h.startswith("http") or h in seen:
            continue
        low = h.lower()
        if not any(d in low for d in _PORTAL_TICKET_DOMAINS):
            continue
        seen.add(h)
        out.append({"label": _ticket_label(h), "url": h})
    return out


def parse_idolgenba_page(text: str, date_iso: str, regions=("osaka", "kobe")) -> list:
    """アイドル現場(idolgenba.com) 날짜별 카드(<article>) → 상세 레코드.
    제목·회장·최근접역·출연진은 링크 앵커에서, 시간·D代는 카드 텍스트에서 뽑는다."""
    out = []
    for art in re.findall(r"<article\b.*?</article>", text, re.S):
        try:
            href = re.search(r'href="(/events/[0-9a-f\-]{36})"', art)
            if not href:
                continue
            tm = re.search(r'<h3[^>]*>\s*<a[^>]*href="/events/[^"]+"[^>]*>(.*?)</a>\s*</h3>', art, re.S)
            title = _clean_text(tm.group(1)) if tm else ""
            vm = re.search(r'href="/venues/[^"]+"[^>]*>(.*?)</a>\s*(?:<span[^>]*>(.*?)</span>)?', art, re.S)
            venue = ""
            station = ""
            if vm:
                venue = _clean_text(re.sub(r"<!--.*?-->", "", vm.group(1))).lstrip("＠@ ").strip()
                if "詳しくは" in venue or len(venue) > 40:
                    venue = ""
                if vm.group(2):
                    station = _clean_text(re.sub(r"<!--.*?-->", "", vm.group(2))).strip("（）() ")
            if not title:
                L = _lines(art)
                title = L[0] if L else ""
            if not title:
                continue
            rec = {"source": "idolgenba", "date": date_iso,
                   "detailUrl": "https://idolgenba.com" + href.group(1),
                   "title": title,
                   "venue": venue, "station": station}
            txt = _clean_text(art)
            m = re.search(r"OPEN\s+(\d{1,2}:\d{2})", txt)
            if m:
                rec["openTime"] = _hhmm(m.group(1))
            m = re.search(r"START\s+(\d{1,2}:\d{2})", txt)
            if m:
                rec["startTime"] = _hhmm(m.group(1))
            m = re.search(r'rounded border px-1\.5[^>]*>([^<]{1,14})</span>', art)
            if m:
                rec["type"] = _clean_text(m.group(1))
            m = re.search(r"D代[^\s<]{0,14}|ドリンク[^\s<]{0,14}", txt)
            if m:
                rec["drink"] = m.group(0).strip()
            # 출연진: 그룹 링크 앵커(data-ga-name / /groups/...)만
            # 2026-12-24 밤부터 카드 앵커가 `<a href="/groups/…">팀명<span>10:05</span></a>` 처럼
            # 출연 시각 span을 품어서, 앵커 안 텍스트를 `[^<]+` 로 보던 정규식이 팀을 통째로 놓쳤다.
            # span을 걷어낸 뒤 앵커 안 텍스트를 팀명으로 쓴다(구 마크업 평문 앵커도 그대로 통과).
            lineup = []
            for gm in re.finditer(r'href="/groups/[^"]+"[^>]*>(.*?)</a>', art, re.S):
                inner = re.sub(r"<span\b[^>]*>.*?</span>", "", gm.group(1), flags=re.S)
                name = _clean_text(re.sub(r"<[^>]+>", "", inner))
                if name and name not in lineup:
                    lineup.append(name)
            if lineup:
                rec["lineup"] = lineup[:LINEUP_MAX]
            links = _ticket_links_from(art)
            if links:
                rec["ticketLinks"] = links
            # 카드에 "ほかN組 →" 로 출연진이 잘린 경우 — 상세 페이지 JSON-LD 로 채운다.
            more = re.search(r'href="(/events/[0-9a-f\-]{36})"[^>]*>\s*ほか\d+組', art)
            if more:
                rec["moreLineupUrl"] = "https://idolgenba.com" + more.group(1)
            region = classify_region(" ".join([venue, station, title]))
            if regions and region not in regions:
                continue
            rec["region"] = region
            out.append(rec)
        except Exception:  # noqa: BLE001 - 카드 하나 파싱 실패는 건너뛴다
            continue
    return out


_IW_RE = re.compile(
    r'<h3[^>]*class="iw-l-day"[^>]*data-ymd="(\d{8})"[^>]*>|<a[^>]*class="iw-l-ev"[^>]*href="(https://idolwatch\.jp/event/\d+)"[^>]*>(.*?)</a>',
    re.S)


def parse_idolwatch_page(text: str, regions=("osaka", "kobe")) -> list:
    out = []
    cur_date = ""
    for m in _IW_RE.finditer(text):
        if m.group(1):
            d = m.group(1)
            cur_date = "%s-%s-%s" % (d[:4], d[4:6], d[6:8])
            continue
        if not cur_date:
            continue
        url, blk = m.group(2), m.group(3)
        try:
            t_m = re.search(r'class="iw-l-ev__title"[^>]*>(.*?)</span>', blk, re.S)
            if not t_m:
                continue
            rec = {"source": "idolwatch", "date": cur_date, "detailUrl": url,
                   "title": _clean_text(t_m.group(1))}
            meta_m = re.search(r'class="iw-l-ev__meta"[^>]*>(.*?)</span>', blk, re.S)
            if meta_m:
                hm = re.search(r"(\d{1,2}:\d{2})", _clean_text(meta_m.group(1)))
                if hm:
                    rec["startTime"] = _hhmm(hm.group(1))
                    rec["timeText"] = "START %s" % rec["startTime"]
            v_m = re.search(r'class="iw-l-ev__venue"[^>]*>(.*?)</span>', blk, re.S)
            if v_m:
                rec["venue"] = _clean_text(re.sub(r"<svg.*?</svg>", " ", v_m.group(1), flags=re.S))
            rec["lineup"] = [_clean_text(x) for x in re.findall(r'class="iw-l-chip"[^>]*>(.*?)</span>', blk, re.S)][:LINEUP_MAX]
            region = classify_region(" ".join([rec.get("venue", ""), rec["title"]]))
            if regions and region not in regions:
                continue
            rec["region"] = region
            out.append(rec)
        except Exception:  # noqa: BLE001
            continue
    return out


_IL_RE = re.compile(
    r'<h2[^>]*>\s*(\d{4})/(\d{1,2})/(\d{1,2})\([^)]*\)\s*</h2>|<a class="ev-row" href="/events/(\d+)">(.*?)</a>',
    re.S)


def parse_idol_live_page(text: str, regions=("osaka", "kobe")) -> list:
    out = []
    cur_date = ""
    for m in _IL_RE.finditer(text):
        if m.group(1):
            cur_date = "%04d-%02d-%02d" % (int(m.group(1)), int(m.group(2)), int(m.group(3)))
            continue
        if not cur_date:
            continue
        eid, blk = m.group(4), m.group(5)
        try:
            t_m = re.search(r'<span class="ev-title">(.*?)</span>', blk, re.S)
            if not t_m:
                continue
            rec = {"source": "idol_live", "date": cur_date,
                   "detailUrl": "https://idol-live.net/events/%s" % eid,
                   "title": _clean_text(t_m.group(1))}
            tm = re.search(r'class="ev-time">(\d{1,2}:\d{2})<', blk)
            if tm:
                rec["startTime"] = _hhmm(tm.group(1))
                rec["timeText"] = "START %s" % rec["startTime"]
            bm = re.search(r'class="ev-badge">([^<]{1,12})<', blk)
            if bm:
                rec["type"] = _clean_text(bm.group(1))
            vm = re.search(r"</span>([^<]{1,60}?)<!-- -->（", blk)
            if vm:
                rec["venue"] = re.sub(r"[（(][^）)]*(?:府|県|都|道)[）)]\s*$", "", vm.group(1)).strip()
            pm = re.search(r'class="ev-perf">(.*?)</span>', blk, re.S)
            if pm:
                rec["lineup"] = [x.strip() for x in _clean_text(pm.group(1)).split(" / ") if x.strip()][:LINEUP_MAX]
            region = classify_region(" ".join([rec.get("venue", ""), rec.get("title", "")]))
            if regions and region not in regions:
                continue
            rec["region"] = region
            out.append(rec)
        except Exception:  # noqa: BLE001
            continue
    return out


def collect_portal_sources(today: datetime.date, now: datetime.datetime, regions=("osaka", "kobe")):
    """전국 포털 3곳에서 오사카·간사이 일정을 모은다. 소스 하나 실패해도 나머지로 계속."""
    try:
        days = int(os.environ.get("IDOL_PORTAL_DAYS", "14") or 14)
    except ValueError:
        days = 14
    days = max(1, min(days, 30))
    report = {"regions": list(regions), "sources": {}}
    records = []

    if _portal_enabled("idolgenba"):
        st = {"pages_ok": 0, "pages_failed": 0, "errors": []}
        got = []

        def _day(i):
            d = (today + datetime.timedelta(days=i)).isoformat()
            try:
                text = _http_get_text("https://idolgenba.com/schedule/%s" % d, 25)
                time.sleep(1.2)  # 사이트 부담을 줄이려 요청 사이 간격
                return d, parse_idolgenba_page(text, d, regions), None
            except Exception as exc:  # noqa: BLE001
                return d, None, type(exc).__name__

        import idol_extra_sources as _extra_src
        # 14일치를 한 날씩 순차로 받으면 14×~2초 — 호스트 동시 3 이하로 묶어 병렬로 받는다.
        for d, day_got, err in _extra_src.map_parallel(_day, list(range(days)), workers=3):
            if err is not None:
                st["pages_failed"] += 1
                st["errors"].append("%s %s" % (d, err))
                continue
            st["pages_ok"] += 1
            got.extend(day_got)
        st["records"] = len(got)
        if got:
            try:
                st["lineup_expanded"] = _extra_src.expand_idolgenba_lineups(got).get("expanded", 0)
            except Exception:  # noqa: BLE001 - 상세 확장 실패는 카드 자체에 영향 없음
                st["lineup_expanded"] = 0
        report["sources"]["idolgenba"] = st
        records.extend(got)
    else:
        report["sources"]["idolgenba"] = {"skipped": True, "records": 0}

    if _portal_enabled("idol_live"):
        try:
            text = _http_get_text("https://idol-live.net/events/osaka", 25)
            got = parse_idol_live_page(text, regions)
            report["sources"]["idol_live"] = {"pages_ok": 1, "records": len(got)}
            records.extend(got)
        except Exception as exc:  # noqa: BLE001
            report["sources"]["idol_live"] = {"records": 0, "error": type(exc).__name__}
        time.sleep(1.0)
    else:
        report["sources"]["idol_live"] = {"skipped": True, "records": 0}

    # 도쿄 2차 대확장(2026-12-27) — 1요청으로 도쿄 오늘 일정 223건. 새 소스 키(idol_live_tokyo)라
    # 옛 포털 캐시에는 이 키가 없어 PORTAL_REQUIRED_SOURCES 로 첫 1회 새로 수집된다.
    if _portal_enabled("idol_live") and (not regions or "tokyo" in regions):
        try:
            text = _http_get_text("https://idol-live.net/events/tokyo", 25)
            got = parse_idol_live_page(text, ("tokyo",))
            report["sources"]["idol_live_tokyo"] = {"pages_ok": 1, "records": len(got)}
            records.extend(got)
        except Exception as exc:  # noqa: BLE001
            report["sources"]["idol_live_tokyo"] = {"records": 0, "error": type(exc).__name__}
        time.sleep(1.0)
    else:
        report["sources"]["idol_live_tokyo"] = {"skipped": True, "records": 0}

    if _portal_enabled("idolwatch"):
        try:
            text = _http_get_text("https://idolwatch.jp/live/osaka?es=all", 25)
            got = parse_idolwatch_page(text, regions)
            report["sources"]["idolwatch"] = {"pages_ok": 1, "records": len(got)}
            records.extend(got)
        except Exception as exc:  # noqa: BLE001
            report["sources"]["idolwatch"] = {"records": 0, "error": type(exc).__name__}
    else:
        report["sources"]["idolwatch"] = {"skipped": True, "records": 0}

    # 도쿄 2차 대확장(2026-12-27) — idolwatch 도쿄 2페이지(pg=1,2) +32건.
    if _portal_enabled("idolwatch") and (not regions or "tokyo" in regions):
        try:
            got = []
            pages_ok = 0
            for pg in (1, 2):
                url = ("https://idolwatch.jp/live/tokyo?es=all" if pg == 1
                       else "https://idolwatch.jp/live/tokyo?es=all&pg=%d" % pg)
                text = _http_get_text(url, 25)
                pages_ok += 1
                got.extend(parse_idolwatch_page(text, ("tokyo",)))
                time.sleep(0.6)
            report["sources"]["idolwatch_tokyo"] = {"pages_ok": pages_ok, "records": len(got)}
            records.extend(got)
        except Exception as exc:  # noqa: BLE001
            report["sources"]["idolwatch_tokyo"] = {"records": 0, "error": type(exc).__name__}
    else:
        report["sources"]["idolwatch_tokyo"] = {"skipped": True, "records": 0}

    # 추가 소스 — TicketDive·TIGET 검색, 주요 회장 공식 스케줄, LivePocket·Eventernote·LiveFans.
    if _portal_enabled("extra"):
        try:
            import idol_extra_sources as _extra_src
            extra_records, extra_report = _extra_src.collect(
                today, regions, long_horizon=portal_long_horizon_days(today), now=now)
            cache_files = extra_report.pop("cache_files", None) or {}
            if cache_files:
                report["cache_files"] = cache_files
            report["sources"].update(extra_report.get("sources") or {})
            report["extra_records"] = len(extra_records)
            records.extend(extra_records)
        except Exception as exc:  # noqa: BLE001 - 추가 소스 실패는 기존 포털만으로 계속
            report["sources"]["extra"] = {"records": 0, "error": type(exc).__name__}
    else:
        report["sources"]["extra"] = {"skipped": True, "records": 0}

    # 💰 상세 캐시(priceAware)의 공식 가격을 모든 소스 레코드의 빈 price 에만 채운다(TicketDive·TIGET 링크 포함).
    try:
        import idol_extra_sources as _extra_price
        report["cached_prices_filled"] = _extra_price.apply_cached_portal_prices(records)
    except Exception as exc:  # noqa: BLE001 - 가격 보강 실패는 수집 자체에 영향 없음
        report["cached_prices_filled"] = 0
        report["cached_prices_error"] = type(exc).__name__

    report["records_total"] = len(records)
    return records, report


_TITLE_AT_TAIL = re.compile(r"\s*[@＠][^\s@＠]*\s*$")
_TITLE_DECL_TAIL = re.compile(r"(?:詳細|開催|実施|発売|追加|出演|情報|デビュー|のお知らせ)*(?:決定|発表|公開|のお知らせ)$")


def _title_similar(a: str, b: str) -> bool:
    """두 공연명이 같은 공연인지 — 정규화 후 같거나 포함 관계.

    출처마다 붙이는 꼬리표가 달라도 같은 공연으로 묶는다:
    Eventernote 는 제목 끝에 ' @会場' 을 붙이고('…[大阪会場] @あべのキューズモール'),
    공식 페이지는 '…詳細決定！'·'…開催決定！' 같은 선언문을 달기도 한다
    (2026-12-27 逢田梨香子 あべのキューズモール: eventernote 과 qs_abeno 중복).
    """
    sa = _TITLE_AT_TAIL.sub("", str(a or ""))
    sb = _TITLE_AT_TAIL.sub("", str(b or ""))
    na, nb = _norm_name(sa), _norm_name(sb)
    if not na or not nb:
        return False
    if na == nb:
        return True
    if min(len(na), len(nb)) >= 4 and (na in nb or nb in na):
        return True
    ta = _TITLE_DECL_TAIL.sub("", na)
    tb = _TITLE_DECL_TAIL.sub("", nb)
    if ta != na or tb != nb:
        if min(len(ta), len(tb)) >= 4 and (ta in tb or tb in ta):
            return True
    return False


def _venue_prefix(v: str) -> str:
    return _venue_key(v)[:6]


def build_portal_events(records: list, today: datetime.date, horizon_days: int = None, long_horizon_days: int = None):
    """포털 레코드 → 이벤트. (날짜+회장+공연명) 기준으로 소스 간 중복을 제거하고,
    정보가 더 많은 소스(idolgenba)를 우선한다."""
    prio = {"idolgenba": 0, "gorilla": 0, "zepp": 0, "namba_hatch": 0, "sunhall": 0,
            "esaka_muse": 0, "kyoto_muse": 0, "kobe_world": 0,
            "tower_shibuya": 0, "riverplace": 0, "qs_abeno": 0, "qs_morinomiya": 0,
            "ticketdive": 1, "tiget": 2,
            "livepocket": 3, "eventernote": 4, "livefans": 5,
            "idol_live": 8, "idolwatch": 9}
    best = {}
    order = []
    dropped = 0
    for rec in sorted(records, key=lambda r: (prio.get(r.get("source"), 9), r.get("date", ""))):
        t_norm = _norm_name(rec.get("title") or "")
        if not t_norm:
            continue
        if is_non_idol_band_event(rec):
            dropped += 1
            continue
        vkey = _venue_key(rec.get("venue") or "")
        k = (rec.get("date", ""), vkey, t_norm)
        if k not in best:
            # 같은 날 · 비슷한 회장(앞 6글자) · 포함 관계의 제목이면 같은 공연으로 본다
            vp = vkey[:6]
            for ok_key in order:
                if ok_key[0] != k[0] or not vp or ok_key[1][:6] != vp:
                    continue
                if _title_similar(ok_key[2], t_norm):
                    k = ok_key
                    break
        if k in best:
            cur = best[k]
            for f in ("venue", "station", "openTime", "startTime", "timeText", "drink",
                      "detailUrl", "lineup", "ticketLinks", "type", "price",
                      "ticketSales", "walkIn", "walkInNoteJa", "walkInNoteKo", "ticketSaleStart", "saleEnd"):
                if not cur.get(f) and rec.get(f):
                    cur[f] = rec[f]
            # 라운드10 — 소스 간 중복 병합에서도 더 긴 lineup 이 이긴다(30팀 하드캡 시절 캐시 확장).
            rec_lu = rec.get("lineup") if isinstance(rec.get("lineup"), list) else []
            cur_lu = cur.get("lineup") if isinstance(cur.get("lineup"), list) else []
            if len(rec_lu) > len(cur_lu):
                cur["lineup"] = rec_lu
            cur.setdefault("also_from", [])
            if rec.get("source") not in cur["also_from"]:
                cur["also_from"].append(rec.get("source"))
            dropped += 1
            continue
        r = dict(rec)
        best[k] = r
        order.append(k)
    events = []
    seen_ids = set()
    last_iso = ""
    if horizon_days is not None:
        last_iso = (today + datetime.timedelta(days=horizon_days)).isoformat()
    long_last_iso = ""
    if long_horizon_days is not None:
        long_last_iso = (today + datetime.timedelta(days=long_horizon_days)).isoformat()
    for k in order:
        rec = best[k]
        if rec.get("date", "") < today.isoformat():
            continue
        if last_iso and rec.get("date", "") > last_iso:
            if not (long_last_iso and rec.get("long") and rec.get("date", "") <= long_last_iso):
                continue
        ev = _portal_to_event(rec)
        if ev["id"] in seen_ids or public_safety_violations(json.dumps(ev, ensure_ascii=False)):
            dropped += 1
            continue
        seen_ids.add(ev["id"])
        events.append(ev)
    events.sort(key=lambda e: (e["start"], e["id"]))
    return events, dropped


def _portal_to_event(rec: dict) -> dict:
    day = datetime.date.fromisoformat(rec["date"])
    lineup = [str(x).strip() for x in (rec.get("lineup") or [])
              if str(x).strip() and not is_placeholder_team_name(str(x).strip())][:LINEUP_MAX]
    title = (rec.get("title") or (lineup[0] if lineup else "공연")).strip()
    venue = (rec.get("venue") or "회장 미확인").strip()
    digest = hashlib.sha1((rec.get("detailUrl") or (rec["date"] + title)).encode("utf-8")).hexdigest()[:10]
    time_str = ""
    if rec.get("openTime") and rec.get("startTime"):
        time_str = "OPEN %s / START %s" % (rec["openTime"], rec["startTime"])
    elif rec.get("startTime"):
        time_str = "START %s" % rec["startTime"]
    elif rec.get("timeText"):
        time_str = rec["timeText"]
    region = rec.get("region", "osaka")
    ev = {
        "id": "portal-%s-%s" % (str(rec.get("source", "p"))[:4], digest),
        "cat": "chika",
        "catLabel": CAT_LABEL["chika"],
        "region": region,
        "regionLabel": REGION_LABEL.get(region, "전국"),
        "nook": region == "osaka",
        "auto": True,
        "portal": True,
        "sourceSite": rec.get("source", ""),
        "detailUrl": rec.get("detailUrl") or "",
        "artist": title,
        "tour": "출처: %s" % (PORTAL_SOURCES_KO.get(rec.get("source")) or PORTAL_SOURCES.get(rec.get("source"), rec.get("source", ""))),
        "venue": venue,
        "start": rec["date"],
        "end": rec["date"],
        "dateLabel": "%d.%d.%d(%s)" % (day.year, day.month, day.day, DOW[day.weekday()]),
        "time": time_str or "공식 스케줄 확인",
        "openTime": rec.get("openTime", ""),
        "startTime": rec.get("startTime", ""),
        "timeText": rec.get("timeText", ""),
        "lineup": lineup,
        "price": rec.get("price", ""),
        "ticketNote": AUTO_TICKET_NOTE_KO,
        "overlapNote": None,
        "stay": {"mode": "fixed", "checkin": rec["date"],
                 "checkout": (day + datetime.timedelta(days=1)).isoformat(), "nights": 1, "adults": 2},
        "searchQuery": "",
        "search": " ".join([title, venue] + lineup).lower(),
    }
    # JA 출처 표기 — "出典：X" (X = 소스 이름, 일본어 표기 그대로)
    _src_ja = PORTAL_SOURCES.get(rec.get("source"), rec.get("source", ""))
    if _src_ja:
        ev["tourJa"] = "出典：%s" % _src_ja
    # 오사카 밖 포털 공연: 회장·지역에서 도시 권역을 정확히 잡는다('Japan' 전역 폴백 금지)
    ev["searchQuery"] = airbnb_search_query(ev)
    if rec.get("ticketLinks"):
        ev["ticketLinks"] = rec["ticketLinks"]
    if rec.get("drink"):
        ev["price"] = (ev.get("price", "") + " / " + rec["drink"]).strip(" /")
    if rec.get("station"):
        ev["station"] = rec["station"]
    if rec.get("type"):
        ev["eventType"] = rec["type"]
    if rec.get("organizerName"):
        ev["organizerName"] = rec["organizerName"]
    if rec.get("organizerUrl"):
        ev["organizerUrl"] = rec["organizerUrl"]
    # 티켓 판매 일정·당일권(워크인) 근거 — 소스(수집 시점)에서 확인된 값만 옮긴다. 추정값은 없다.
    for f in ("ticketSales", "saleEnd", "walkIn", "walkInNoteJa", "walkInNoteKo", "ticketSaleStart"):
        if rec.get(f):
            ev[f] = rec[f]
    if rec.get("also_from"):
        ev["alsoFrom"] = rec["also_from"]
    return ev


def _portal_age_hours(now: datetime.datetime):
    try:
        doc = load_json(PORTAL_PATH)
        prev = datetime.datetime.fromisoformat(doc.get("generatedAt") or "")
        if prev.tzinfo is None:
            prev = prev.replace(tzinfo=JST)
        return (now - prev).total_seconds() / 3600.0, doc
    except Exception:
        return None, None


def carry_over_extra_region_events(prev_events, events, regions, today: datetime.date, horizon_days: int = 14):
    """이번 수집 지역(regions) 밖의 직전 캐시 이벤트를 기간 안이면 이어받는다.

    기본 수집은 osaka,kobe만 다시 긁는다. 수동 보강으로 캐시에 들어간 도쿄·지방(다른 지역)
    공연을 그대로 두면 다음 수집에 통째로 사라지므로(2026-12-23 사고), 기간 안(오늘~horizon)
    이벤트는 새 수집분에 합친다. 날짜가 지난 이벤트는 이어받지 않는다.
    """
    last_iso = (today + datetime.timedelta(days=horizon_days)).isoformat()
    today_iso = today.isoformat()
    seen_ids = {e.get("id") for e in events if isinstance(e, dict)}
    seen_keys = {(e.get("start"), _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
                 for e in events if isinstance(e, dict)}
    carried = []
    for e in prev_events or []:
        if not isinstance(e, dict) or not e.get("id"):
            continue
        if e.get("region") in regions:
            continue
        start = e.get("start") or ""
        end = e.get("end") or start
        if not start or oshiste_event_end.ended_before_day(_patched_view(e), today) or start > last_iso:
            continue
        if e["id"] in seen_ids:
            continue
        key = (start, _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
        if key in seen_keys:
            continue
        carried.append(e)
        seen_ids.add(e["id"])
        seen_keys.add(key)
    if not carried:
        return list(events), []
    merged = sorted(list(events) + carried, key=lambda e: (e.get("start") or "", e.get("id") or ""))
    return merged, carried


PORTAL_MANUAL_PATH = os.path.join(BASE, "data", "idol_portal_manual.json")


def load_portal_manual() -> dict:
    """포털 자동 수집이 지워 버리는 수동 보강분(data/idol_portal_manual.json).

    - events: 기본 수집 지역(osaka,kobe) 밖의 도쿄·지방 공연 등 손으로 넣은 이벤트
    - patches: 자동 수집으로는 비어 버리는 필드(예: 단독 공연 라인업)의 수동 보정
    수집이 새로 돌 때마다 build_portal_events 결과 위에 다시 덮어쓴다(2026-12-23 유실 사고 재발 방지).
    """
    try:
        doc = load_json(PORTAL_MANUAL_PATH)
    except Exception:  # noqa: BLE001 - 파일이 없으면 보강 없이 자동 수집만
        doc = {}
    events = [e for e in (doc.get("events") or []) if isinstance(e, dict) and e.get("id")]
    patches = {k: v for k, v in (doc.get("patches") or {}).items()
               if isinstance(k, str) and isinstance(v, dict)}
    return {"events": events, "patches": patches}


def apply_portal_manual(events, manual, today: datetime.date, horizon_days: int = 14):
    """수동 보강 이벤트(기간 안)를 합치고 patches 의 필드를 덮어쓴다. (합친 이벤트, 통계)"""
    patches = manual.get("patches") or {}
    out = []
    patched = 0
    for e in events:
        if isinstance(e, dict) and e.get("id") in patches:
            patch = patches[e["id"]]
            if any(e.get(k) != v for k, v in patch.items()):
                e = dict(e)
                e.update(patch)
                patched += 1
        out.append(e)
    last_iso = (today + datetime.timedelta(days=horizon_days)).isoformat()
    today_iso = today.isoformat()
    seen_ids = {e.get("id") for e in out if isinstance(e, dict)}
    seen_keys = {(e.get("start"), _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
                 for e in out if isinstance(e, dict)}
    added = []
    for e in manual.get("events") or []:
        if not isinstance(e, dict) or not e.get("id"):
            continue
        start = e.get("start") or ""
        end = e.get("end") or start
        if not start or oshiste_event_end.ended_before_day(_patched_view(e), today) or start > last_iso:
            continue
        if e["id"] in seen_ids:
            continue
        key = (start, _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
        if key in seen_keys:
            continue
        added.append(e)
        seen_ids.add(e["id"])
        seen_keys.add(key)
    if added:
        out = sorted(list(out) + added, key=lambda e: (e.get("start") or "", e.get("id") or ""))
    return out, {"manual_added": len(added), "manual_patched": patched}


def merge_ticketdive_refresh(events: list, td_events: list) -> tuple:
    """포털 캐시(신선)에 TicketDive 최신 검색분을 합친다 — (events, stats).

    - 같은 공연이 이미 있으면(같은 id 또는 날짜·회장 앞 6글자·제목 포함관계) 새로 넣지 않고 빈 칸만 채운다.
    - 없으면 뒤에 붙인다. 두 번 돌려도 중복이 생기지 않는다.
    """
    out = [dict(e) for e in (events or []) if isinstance(e, dict)]
    by_id = {e.get("id"): e for e in out if e.get("id")}
    idx = [(e.get("id"), e.get("start") or "", _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
           for e in out]
    fill_fields = ("venue", "time", "openTime", "startTime", "timeText", "lineup", "detailUrl", "ticketLinks",
                   "price", "ticketSales", "walkIn", "walkInNoteJa", "walkInNoteKo", "ticketSaleStart", "saleEnd")

    def _missing(v):
        return not v or v in ("회장 미확인", "공식 스케줄 확인")

    expanded = 0

    def _fill(cur, te):
        nonlocal expanded
        changed = False
        for f in fill_fields:
            if _missing(cur.get(f)) and te.get(f):
                cur[f] = te[f]
                changed = True
        # 라운드10 — 새 파싱 결과가 캐시보다 긴 lineup 이면 교체한다(30팀 하드캡 시절 캐시 확장).
        # 예: 기존 캐시 30팀 → 새 TicketDive 검색 35팀. 수동 패치(idol_portal_manual)는 이 뒤에 다시 덮어쓴다.
        cur_lu = cur.get("lineup") if isinstance(cur.get("lineup"), list) else []
        te_lu = te.get("lineup") if isinstance(te.get("lineup"), list) else []
        if len(te_lu) > len(cur_lu):
            cur["lineup"] = list(te_lu)
            changed = True
            expanded += 1
        if changed:
            cur["search"] = " ".join([str(cur.get("artist") or ""), str(cur.get("venue") or "")]
                                     + [str(x) for x in (cur.get("lineup") or [])]).lower()
        return changed

    added = patched = 0
    for te in td_events or []:
        if not isinstance(te, dict):
            continue
        tid = te.get("id")
        if tid in by_id:
            if _fill(by_id[tid], te):
                patched += 1
            continue
        d = te.get("start") or ""
        vk = _venue_key(te.get("venue") or "")
        tn = _norm_name(te.get("artist") or "")
        vp = vk[:6]
        dup = None
        if vp:
            for eid, es, evk, etn in idx:
                if es != d or evk[:6] != vp:
                    continue
                if _title_similar(etn, tn):
                    dup = by_id.get(eid)
                    break
        if dup is not None:
            if _fill(dup, te):
                patched += 1
            continue
        out.append(te)
        by_id[tid] = te
        idx.append((tid, d, vk, tn))
        added += 1
    return out, {"td_added": added, "td_patched": patched, "td_expanded": expanded}


def load_portal_events(today: datetime.date, now: datetime.datetime, dry: bool = False):
    """전국 포털 캐시(data/idol_portal_events.json)가 신선하면 재사용, 아니면 다시 수집.
    기본 12시간 주기라 25분 게이트마다 포털을 긁지 않는다.

    캐시를 재사용하는 동안에도 TicketDive 검색만은 짧은 TTL(기본 1시간)로 새로 읽어
    판매 공개와 동시에 올라온 공연(2026-12-26 dcandy13)을 12시간 기다리지 않고 합친다.
    """
    try:
        hours = float(os.environ.get("IDOL_PORTAL_HOURS", "12") or 12)
    except ValueError:
        hours = 12.0
    force = os.environ.get("IDOL_PORTAL_FORCE", "") == "1"
    age, doc = _portal_age_hours(now)
    regions_env = os.environ.get("IDOL_PORTAL_REGIONS", "osaka,kobe,tokyo")
    regions = tuple(x.strip() for x in regions_env.split(",") if x.strip()) or ("osaka", "kobe", "tokyo")
    try:
        horizon = int(os.environ.get("IDOL_PORTAL_HORIZON_DAYS", "14") or 14)
    except ValueError:
        horizon = 14
    if not force and age is not None and 0 <= age < hours and isinstance(doc.get("events"), list):
        # 새로 추가한 소스의 키가 캐시 report 에 없으면(소스 정의가 늘어난 직후) 한 번은 다시 수집한다.
        cached_srcs = (doc.get("report") or {}).get("sources") or {}
        cache_complete = (not isinstance(cached_srcs, dict) or not cached_srcs
                          or all(k in cached_srcs for k in PORTAL_REQUIRED_SOURCES))
    else:
        cache_complete = False
    if not force and age is not None and 0 <= age < hours and isinstance(doc.get("events"), list) and cache_complete:
        events = [e for e in doc["events"]
                  if isinstance(e, dict) and e.get("id") and (e.get("end") or "")
                  and not oshiste_event_end.ended_by_now(_patched_view(e), now)]
        events, dropped_band = drop_non_idol_band_events(events)
        events, dropped_owarai = drop_owarai_only_venue_events(events)
        events, dropped_non_idol_venue = drop_non_idol_venue_events(events)
        # 수집 제외 팀(9時間1500円) 단독공연 제외 · 섞인 공연 출연진에서 이름 제거(2026-12-30 QA · 12-28 합의).
        events, dropped_excluded_team, _excl_lineup = drop_excluded_team_events(events)
        td_stat = None
        td_text = None
        td_cache_path = None
        if os.environ.get("IDOL_TICKETDIVE_REFRESH", "1").strip() != "0":
            try:
                import idol_extra_sources as _extra_td
                try:
                    ttl = float(os.environ.get("IDOL_TICKETDIVE_TTL_HOURS", "") or _extra_td.TD_SEARCH_TTL_HOURS)
                except ValueError:
                    ttl = _extra_td.TD_SEARCH_TTL_HOURS
                long_days = portal_long_horizon_days(today)
                td_cache_path = os.path.join(BASE, _extra_td.TD_SEARCH_CACHE_REL)
                td_records, td_stat, td_text = _extra_td.load_ticketdive_search(
                    today, regions, td_cache_path, now, long_days, ttl_hours=ttl,
                    force=os.environ.get("IDOL_TICKETDIVE_FORCE", "") == "1")
                if td_records:
                    td_events, _ = build_portal_events(td_records, today, horizon_days=horizon,
                                                      long_horizon_days=long_days)
                    events, mstats_td = merge_ticketdive_refresh(events, td_events)
                    events.sort(key=lambda e: (e.get("start") or "", e.get("id") or ""))
                    td_stat = dict(td_stat or {}, **mstats_td)
            except Exception as exc:  # noqa: BLE001 - 갱신 실패는 캐시 그대로 계속
                td_stat = {"status": "error", "error": type(exc).__name__}
        events, mstats = apply_portal_manual(events, load_portal_manual(), today)
        # TicketDive 갱신·수동 보강으로 뒤늦게 붙은 이벤트에도 お笑い 전용 회장 가드를 한 번 더 적용한다.
        events, dropped_owarai_late = drop_owarai_only_venue_events(events)
        dropped_owarai += dropped_owarai_late
        events, dropped_non_idol_venue_late = drop_non_idol_venue_events(events)
        dropped_non_idol_venue += dropped_non_idol_venue_late
        events, dropped_excluded_team_late, _excl_lineup2 = drop_excluded_team_events(events)
        dropped_excluded_team += dropped_excluded_team_late
        events, dropped_dup = drop_duplicate_events(events)
        events, dropped_alias_dup = dedupe_alias_duplicate_events(events)
        dropped_dup += len(dropped_alias_dup)
        events, dropped_non_admission = drop_non_admission_events(events)
        events, dropped_notice = drop_notice_events(events)
        rep = dict(doc.get("report") or {})
        rep.update({"status": "cached", "age_hours": round(age, 1), "events_now": len(events)})
        rep.update(mstats)
        if dropped_band:
            rep["dropped_non_idol_band"] = dropped_band
        if dropped_owarai:
            rep["dropped_owarai_venue"] = dropped_owarai
        if dropped_non_idol_venue:
            rep["dropped_non_idol_venue"] = dropped_non_idol_venue
        if dropped_excluded_team:
            rep["dropped_excluded_team"] = dropped_excluded_team
        if dropped_dup:
            rep["dropped_duplicate"] = dropped_dup
        if dropped_non_admission:
            rep["dropped_non_admission"] = dropped_non_admission
        if dropped_notice:
            rep["dropped_notice"] = dropped_notice
        if td_stat is not None:
            rep["ticketdive_refresh"] = td_stat
        if td_text is not None and td_cache_path and not dry:
            try:
                write_if_changed(td_cache_path, td_text)
            except OSError:
                pass
        # 2026-12-31 — 출연진에 섞인 메타 행(東京アイドル劇場（アイゲキ）·お目当て無し 등)을 포털 캐시 저장 전에 뺀다(공개 산출물과 같은 규칙).
        cleaned_placeholder = 0
        for e in events:
            if strip_placeholder_lineup(e):
                cleaned_placeholder += 1
        if cleaned_placeholder:
            rep["cleaned_placeholder"] = cleaned_placeholder
        # 2026-12-31 라운드28 — 이벤트 단위 출연진 표기 분리(ECLAT 'Ayaka' → 'Ayaka（ECLAT）')도 포털 캐시 저장 전에 적용한다.
        split_dup = sum(apply_lineup_event_name_fixes(e) for e in events)
        if split_dup:
            rep["lineup_dup_split"] = split_dup
        text = None
        td_changed = bool(td_stat and (td_stat.get("td_added") or td_stat.get("td_patched")))
        manual_changed = bool(mstats and mstats.get("manual_patched"))
        if dropped_band or dropped_owarai or dropped_non_idol_venue or dropped_excluded_team or dropped_dup or dropped_non_admission or dropped_notice or td_changed or manual_changed or cleaned_placeholder or split_dup:
            new_doc = dict(doc)
            new_doc["events"] = events
            new_doc["report"] = rep
            if td_changed:
                new_doc["ticketdiveRefreshedAt"] = now.isoformat(timespec="seconds")
            text = json.dumps(new_doc, ensure_ascii=False, indent=1) + "\n"
        return events, rep, (None if dry else text)
    prev_doc = doc if isinstance(doc, dict) else {}
    records, report = collect_portal_sources(today, now, regions)
    cache_files = report.pop("cache_files", None) or {}
    events, dropped = build_portal_events(records, today, horizon_days=horizon,
                                          long_horizon_days=portal_long_horizon_days(today))
    # 상세/장소 캐시(LivePocket JSON-LD·LiveFans) — 계산된 텍스트를 그대로 저장한다(드라이런 제외).
    if not dry:
        for rel, ctext in cache_files.items():
            try:
                write_if_changed(os.path.join(BASE, rel), ctext)
            except OSError:
                pass
    # 이번 수집 지역 밖(도쿄·지방 등) 직전 캐시 이벤트 — 수동 보강분이 다음 수집에 지워지지 않게 이어받는다.
    events, carried = carry_over_extra_region_events(prev_doc.get("events"), events, regions, today, horizon)
    # 수동 보강 파일(data/idol_portal_manual.json)의 이벤트·필드 패치를 덮어쓴다.
    events, mstats = apply_portal_manual(events, load_portal_manual(), today, horizon)
    # 비아이돌 밴드 제외 규칙 — 수동 보강·이어받기 뒤 마지막으로 한 번 더 거른다.
    events, dropped_band = drop_non_idol_band_events(events)
    if dropped_band:
        report["dropped_non_idol_band"] = dropped_band
    # お笑い 전용 회장 제외 — 수동 보강·이어받기 뒤 마지막으로 한 번 더 거른다(재발 방지 가드).
    events, dropped_owarai = drop_owarai_only_venue_events(events)
    if dropped_owarai:
        report["dropped_owarai_venue"] = dropped_owarai
    # 비아이돌 전용 회장(사진 촬영 스튜디오) 제외 — 수동 보강·이어받기 뒤 마지막으로 한 번 더 거른다(재발 방지 가드).
    events, dropped_non_idol_venue = drop_non_idol_venue_events(events)
    if dropped_non_idol_venue:
        report["dropped_non_idol_venue"] = dropped_non_idol_venue
    # 수집 제외 팀(9時間1500円) 가드 — 새 수집 결과에도 마지막으로 적용한다(2026-12-30 QA).
    events, dropped_excluded_team, _excl_lineup = drop_excluded_team_events(events)
    if dropped_excluded_team:
        report["dropped_excluded_team"] = dropped_excluded_team
    # 중복 쌍 정리 — 같은 규칙을 새 수집 결과에도 마지막으로 적용한다.
    events, dropped_dup = drop_duplicate_events(events)
    events, dropped_alias_dup = dedupe_alias_duplicate_events(events)
    dropped_dup += len(dropped_alias_dup)
    if dropped_dup:
        report["dropped_duplicate"] = dropped_dup
    # 입장권이 아닌 모금·응모·특전企划 카드(LivePocket) — 새 수집 결과에도 적용.
    events, dropped_non_admission = drop_non_admission_events(events)
    if dropped_non_admission:
        report["dropped_non_admission"] = dropped_non_admission
    # 휴업·휴관 안내문이 공연 제목으로 들어온 카드 — 새 수집 결과에도 적용(2027-01-01 DESEO 재발 방지).
    events, dropped_notice = drop_notice_events(events)
    if dropped_notice:
        report["dropped_notice"] = dropped_notice
    report["status"] = "collected"
    # 2026-12-31 — 새 수집 결과에도 출연진 메타 행(東京アイドル劇場（アイゲキ）·お目当て無し 등)을 저장 전에 뺀다.
    cleaned_placeholder = 0
    for e in events:
        if strip_placeholder_lineup(e):
            cleaned_placeholder += 1
    if cleaned_placeholder:
        report["cleaned_placeholder"] = cleaned_placeholder
    # 2026-12-31 라운드28 — 이벤트 단위 출연진 표기 분리(ECLAT 'Ayaka' → 'Ayaka（ECLAT）')도 저장 전에 적용.
    split_dup = sum(apply_lineup_event_name_fixes(e) for e in events)
    if split_dup:
        report["lineup_dup_split"] = split_dup
    report["unique_events"] = len(events)
    report["duplicates_removed"] = dropped
    carried_regions = sorted({e.get("region") for e in carried if e.get("region")})
    if carried:
        report["carried_over"] = len(carried)
        report["carried_regions"] = carried_regions
    report.update(mstats)
    extra_regions = sorted({e.get("region") for e in events
                            if e.get("region") and e.get("region") not in regions})
    doc_regions = list(regions) + [r for r in extra_regions if r not in regions]
    doc = {"schema": 1, "generatedAt": now.isoformat(timespec="seconds"), "regions": doc_regions,
           "sources": report.get("sources", {}), "report": report, "events": events}
    text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
    return events, report, (None if dry else text)


def merge_all_events(curated: list, live_auto: list, portal_events: list):
    """수동 + 라이브하우스 자동 + 포털 자동을 합치고 (날짜+회장+공연명) 기준 중복을 뺀다."""
    index = _curated_chika_index(curated)
    seen = set()
    seen_short = set()
    out = list(curated) + list(live_auto)
    for e in out:
        v = _venue_key(e.get("venue") or "")
        t = _norm_name(e.get("artist") or "")
        seen.add((e["start"], v, t))
        if len(t) >= 8:
            seen_short.add((e["start"], v, t[:12]))
    kept = 0
    dropped = 0
    seen_portal_ids = set()
    for e in portal_events:
        if e.get("id") in seen_portal_ids:
            dropped += 1
            continue
        seen_portal_ids.add(e.get("id"))
        t = _norm_name(e.get("artist") or "")
        v = _venue_key(e.get("venue") or "")
        if not t:
            dropped += 1
            continue
        if (e["start"], v, t) in seen or (len(t) >= 8 and (e["start"], v, t[:12]) in seen_short):
            dropped += 1
            continue
        if curated_match(e["start"], t, index):
            dropped += 1
            continue
        dup = False
        vp = v[:6]
        if vp:
            for oe in out:
                same_v = _venue_prefix(oe.get("venue") or "")[:6] == vp
                if oe["start"] == e["start"] and same_v and _title_similar(oe.get("artist") or "", e.get("artist") or ""):
                    dup = True
                    break
        if dup:
            dropped += 1
            continue
        seen.add((e["start"], v, t))
        if len(t) >= 8:
            seen_short.add((e["start"], v, t[:12]))
        out.append(e)
        kept += 1
    out.sort(key=lambda x: (x["start"], 1 if x.get("auto") else 0))
    return out, {"portal_kept": kept, "portal_dropped": dropped}


# --------------------------------------------------------------------------- 팬 제보 (data/idol_events_user.json)

_FAN_REGION_MAP = {"osaka": "osaka", "kobe": "kobe", "tokyo": "tokyo", "yokohama": "tokyo",
                   "nagoya": "other", "fukuoka": "other", "other": "other"}


def load_user_events(today: datetime.date) -> list:
    """팬 제보(反映済) 공연 data/idol_events_user.json → 카드용 이벤트 dict 목록.

    파일에는 운영자가 확인해 反映済 로 바꾼 제보만 들어 있다(자동 반영 없음).
    오늘 이후 일정만 카드로 쓴다. 출처(공식 링크)는 detailUrl 로 표시된다.
    """
    doc = load_json(USER_EVENTS_PATH)
    out = []
    for e in (doc.get("events") or []):
        if not isinstance(e, dict):
            continue
        d = str(e.get("date") or "")
        if not d or d < today.isoformat():
            continue
        try:
            day = datetime.date.fromisoformat(d)
        except ValueError:
            continue
        region = _FAN_REGION_MAP.get(str(e.get("region") or "other"), "other")
        team = e.get("team") or {}
        name_ja = str(team.get("nameJa") or "").strip()
        name_ko = str(team.get("nameKo") or "").strip()
        artist = name_ja or name_ko or str(e.get("name") or "팬 제보 공연").strip()
        title = str(e.get("name") or artist).strip()
        venue = str(e.get("venue") or "").strip() or "회장 미확인"
        time_val = str(e.get("time") or "").strip()
        if time_val:
            time_val = "OPEN/START %s" % time_val
        ticket_links = []
        if str(e.get("ticketUrl") or "").startswith("http"):
            ticket_links.append({"label": "티켓 페이지", "url": e["ticketUrl"]})
        source = str(e.get("sourceUrl") or "").strip()
        digest = hashlib.sha1(("%s|%s|%s" % (d, artist, title)).encode("utf-8")).hexdigest()[:10]
        ev = {
            "id": "fan-%s" % digest,
            "cat": "fan",
            "catLabel": "팬 제보",
            "region": region,
            "regionLabel": REGION_LABEL.get(region, "전국"),
            "nook": region == "osaka",
            "auto": False,
            "user": True,
            "fanBadge": e.get("badge") or None,
            "sourceSite": "fan",
            "detailUrl": source,
            "artist": artist,
            "tour": "팬이 제보하고 운영이 확인한 공연 · %s" % title,
            "venue": venue,
            "start": d,
            "end": d,
            "dateLabel": "%d.%d.%d(%s)" % (day.year, day.month, day.day, DOW[day.weekday()]),
            "time": time_val or "공식 정보 확인",
            "lineup": [name_ja or name_ko] if (name_ja or name_ko) else [],
            "price": str(e.get("ticketInfo") or "").strip(),
            "ticketNote": "팬 제보 · 운영 확인済 · 출처(공식) 링크에서 확인",
            "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": d,
                     "checkout": (day + datetime.timedelta(days=1)).isoformat(),
                     "nights": 1, "adults": 2},
            "searchQuery": "",
            "search": " ".join([artist, title, venue, "팬제보"]).lower(),
        }
        ev["searchQuery"] = airbnb_search_query(ev)
        if ticket_links:
            ev["ticketLinks"] = ticket_links
        out.append(ev)
    out.sort(key=lambda x: (x["start"], 0 if x.get("fanBadge") else 1))
    return out


def merge_user_events(events: list, user_events: list):
    """수동·자동 일정 + 팬 제보를 (날짜+회장+공연명) 기준 중복 제거로 합친다."""
    seen = set()
    for e in events:
        seen.add((e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or "")))
    out = list(events)
    kept = dropped = 0
    for e in user_events:
        key = (e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        out.append(e)
        kept += 1
    out.sort(key=lambda x: (x["start"], 1 if x.get("auto") else 0))
    return out, {"user_kept": kept, "user_dropped": dropped}


# --------------------------------------------------------------------------- 🇰🇷 서울·부산 K-POP 시범 일정

def _is_korea_event(ev: dict) -> bool:
    """서울·부산 K-POP 시범 카드 여부(region == 'korea'). 난바 숙소 빈방 연계 대상이 아니다."""
    return str(ev.get("region") or "").strip().lower() == "korea"


def korea_ticket_url(ev: dict) -> str:
    """한국 공연 카드 CTA에 쓰는 공식 티켓 URL(첫 ticketLinks, 없으면 빈 문자열)."""
    for link in (ev.get("ticketLinks") or []):
        if isinstance(link, dict) and str(link.get("url") or "").startswith("http"):
            return str(link["url"]).strip()
    return ""


def load_korea_events(today: datetime.date, now: datetime.datetime = None) -> list:
    """data/idol_korea_events.json → 카드용 이벤트 목록. 끝난 일정(end < today)은 뺌다. now 를 주면 종료 시각 기준."""
    try:
        doc = load_json(KOREA_EVENTS_PATH)
    except Exception:  # noqa: BLE001 - 파일이 없으면 시범 탭 없이 계속
        return []
    out = []
    for e in (doc.get("events") or []):
        if not isinstance(e, dict):
            continue
        if (oshiste_event_end.ended_by_now(e, now) if now is not None
                else oshiste_event_end.ended_before_day(e, today)):
            continue
        if not (e.get("id") and e.get("start") and e.get("end")):
            continue
        out.append(e)
    out.sort(key=lambda x: (x["start"], x.get("id") or ""))
    return out


def merge_korea_events(events: list, korea_events: list):
    """기존 일정 + 서울·부산 K-POP을 (날짜+회장+공연명) 중복 제거로 합친다."""
    seen = set()
    for e in events:
        seen.add((e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or "")))
    out = list(events)
    kept = dropped = 0
    for e in korea_events:
        key = (e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        out.append(e)
        kept += 1
    out.sort(key=lambda x: (x["start"], 1 if x.get("auto") else 0))
    return out, {"korea_kept": kept, "korea_dropped": dropped}


# --------------------------------------------------------------------------- 2027년 상반기 대형 공연 (110건)

# 데이터의 noteKo(한국어 메모)에 대한 일본어 표시 — 확인된 5건만.
_H1_NOTE_JA = {
    "maroon5-tokyo-20270202": "東京ドーム3DAYS（1/30・31、2/2）の最終日。1/30・31は別公演。",
    "sixtones-nagoya-20270327": "ナゴヤドーム公式スケジュールでは公演名「1'MM AHEAD」と表記。公式リンクはSTARTOの公演ページ。",
    "bts-tokyo-20270408": "国立競技場7公演のうち4/8・10・11（3公演）。4/9は公演なし。",
    "bts-tokyo-20270424": "国立競技場7公演のうち4/24・25・27・28（4公演）。4/28は13:00開場・16:00開演。",
    "babymonster-seoul-20270507": "各公演の開始時刻・料金は2026-12-22時点で未発表。",
}
_H1_DEFAULT_NOTE_KO = "공식 페이지에서 확인"
_H1_DEFAULT_NOTE_JA = "公式ページで確認"


def load_h1_events(today: datetime.date, now: datetime.datetime = None) -> list:
    """data/idol_2027_h1_events.json(2027년 2~6월 확정 대형 공연 110건) → 카드용 이벤트 목록.

    원본 스키마(artistKo/artistJa/titleKo/titleJa/venueKo/venueJa/targetType …)를 기존 카드
    스키마로 옮긴다. end < today 인 일정·잘못된 날짜·중복 id 는 뺀다.
    한국 일반 가수 제외본(events_2027_h1_korea_excluded.json)은 포함하지 않는다.
    """
    try:
        doc = load_json(H1_EVENTS_PATH)
    except Exception:  # noqa: BLE001 - 파일이 없으면 이 묶음 없이 계속
        return []
    out, seen = [], set()
    for e in (doc.get("events") or []):
        if not isinstance(e, dict):
            continue
        eid = str(e.get("id") or "").strip()
        start = str(e.get("start") or "").strip()
        end = str(e.get("end") or start).strip()
        if not eid or not start or eid in seen or start > end:
            continue
        if (oshiste_event_end.ended_by_now(e, now) if now is not None
                else oshiste_event_end.ended_before_day(e, today)):
            continue
        try:
            day = datetime.date.fromisoformat(start)
            last = datetime.date.fromisoformat(end)
        except ValueError:
            continue
        seen.add(eid)
        artist_ko = str(e.get("artistKo") or e.get("artist") or "").strip()
        artist_ja = str(e.get("artistJa") or e.get("artist") or artist_ko).strip()
        tour_ko = str(e.get("titleKo") or artist_ko).strip()
        tour_ja = str(e.get("titleJa") or e.get("titleKo") or tour_ko).strip()
        venue_ko = str(e.get("venueKo") or "").strip()
        venue_ja = str(e.get("venueJa") or venue_ko).strip()
        open_t = str(e.get("openTime") or "").strip()
        start_t = str(e.get("startTime") or "").strip()
        if open_t and start_t:
            time_val = "OPEN %s / START %s" % (open_t, start_t)
        elif start_t:
            time_val = "START %s" % start_t
        elif open_t:
            time_val = "OPEN %s" % open_t
        else:
            time_val = "공식 안내 확인"
        note_ko = str(e.get("noteKo") or "").strip()
        note_ja = _H1_NOTE_JA.get(eid) or ""
        if note_ko and not note_ja:
            note_ja = _gen_ja(note_ko) if has_ko(note_ko) else note_ko
        if not note_ko:
            note_ko = _H1_DEFAULT_NOTE_KO
            note_ja = note_ja or _H1_DEFAULT_NOTE_JA
        target = str(e.get("targetType") or "idol").strip().lower()
        if target not in TARGET_TYPES:
            target = "idol"
        cat = str(e.get("cat") or "oshi").strip()
        region = str(e.get("region") or "other").strip()
        ev = {
            "id": eid,
            "cat": cat,
            "catLabel": str(e.get("catLabel") or CAT_LABEL.get(cat, cat)),
            "region": region,
            "regionLabel": str(e.get("regionLabel") or REGION_LABEL.get(region, "전국")),
            "nook": bool(e.get("nook")),
            "artist": artist_ko,
            "artistJa": artist_ja,
            "tour": tour_ko,
            "tourJa": tour_ja,
            "venue": venue_ko,
            "venueJa": venue_ja,
            "start": start,
            "end": end,
            "dateLabel": str(e.get("dateLabel") or "%d.%d.%d" % (day.year, day.month, day.day)),
            "time": time_val,
            "ticketNote": note_ko,
            "ticketNoteJa": note_ja,
            "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": start,
                     "checkout": (last + datetime.timedelta(days=1)).isoformat(),
                     "nights": (last - day).days + 1, "adults": 2},
            "searchQuery": str(e.get("searchQuery") or e.get("venueQuery") or venue_ko or "Japan").strip(),
            "search": " ".join(x for x in (artist_ko, artist_ja, tour_ko, tour_ja, venue_ko, venue_ja,
                                           str(e.get("regionLabel") or ""), start, str(e.get("catLabel") or "")) if x).lower(),
            "lineup": [artist_ko] if artist_ko else [],
            "lineupJa": [artist_ja] if artist_ja else [],
            "targetType": target,
        }
        if open_t:
            ev["openTime"] = open_t
        if start_t:
            ev["startTime"] = start_t
        fmt = str(e.get("format") or "").strip().lower()
        if fmt in FORMAT_TYPES:
            ev["format"] = fmt
        price_ko = str(e.get("priceKo") or "").strip()
        if price_ko:
            ev["price"] = price_ko
            ev["price_ja"] = str(e.get("priceJa") or "").strip()
        turl = str(e.get("ticketUrl") or "").strip()
        if turl.startswith(("http://", "https://")):
            ev["ticketLinks"] = [{"label": "티켓", "url": turl}]
        src = str(e.get("sourceUrl") or "").strip()
        if src.startswith(("http://", "https://")):
            ev["detailUrl"] = src
        _copy_verified_offer_fields(e, ev)
        out.append(ev)
    out.sort(key=lambda x: (x["start"], x["id"]))
    return out


def _copy_verified_offer_fields(src: dict, dest: dict):
    """JSON-LD offers·organizer 에만 쓰는 확인된 사실 필드를 원본 이벤트에서 옮긴다.

    - ticketSaleStart: 공식 판매 개시일(YYYY-MM-DD) — 있을 때만 validFrom 으로 쓴다
    - organizerName: 공식 주최자 이름 — 없으면 기존처럼 출연진 이름을 쓴다
    - ticketInStock: True 로 명시된 경우에만 InStock
    """
    sale_start = str(src.get("ticketSaleStart") or "").strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}", sale_start):
        dest["ticketSaleStart"] = sale_start[:10]
    org_name = str(src.get("organizerName") or "").strip()
    if org_name:
        dest["organizerName"] = org_name
    if src.get("ticketInStock") is True:
        dest["ticketInStock"] = True


def merge_h1_events(events: list, h1_events: list):
    """기존 일정 + 2027 상반기 대형 공연을 (날짜+회장+공연명) 중복 제거로 합친다."""
    seen = set()
    for e in events:
        seen.add((e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or "")))
    out = list(events)
    kept = dropped = 0
    for e in h1_events:
        key = (e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        out.append(e)
        kept += 1
    out.sort(key=lambda x: (x["start"], 1 if x.get("auto") else 0))
    return out, {"h1_kept": kept, "h1_dropped": dropped}



# --------------------------------------------------------------------------- 2026.12~2027.06 확정 페스티벌 40건

# noteKo(한국어 메모)의 일본어 표시 — 40건 전부 사람이 옮긴 자연 일본어.
_FESTIVAL_NOTE_JA = {
    "cdj2627-chiba-20261226": "5日間開催（12/26・27・29・30・31、12/28は休演）。全日程SOLD OUT・公式リセール終了。26〜30日はOPEN 9:30／START 12:00、31日はOPEN 12:30／START 15:40。",
    "radiocrazy-osaka-20261226": "12/26〜28の3日間開催。OPEN 10:00／START 11:00（変更の可能性あり）。17周年。",
    "habafes-collection-osaka-20270116": "1/16・17の2日間、テレビ大阪本社1階ホール。はばフェス1周年記念ライブ×ファッションステージ（はばフェス×IDOL FILE）。Day 1 OPEN 11:30／START 12:00、Day 2 OPEN 10:30／START 11:00（予定）。SKE48（1/16・ファッションステージのみ出演）・HKT48（1/17・ファッションステージのみ出演）を含め30組以上が出演。特典会は近隣のドーンセンター、終演後の特典会はテレビ大阪本社1階ホール。12/26 12:00より一般先着販売開始予定。",
    "hatsuyume-tokyo-20270102": "1/2〜3の2日間、お台場サーキットフェス。45組以上出演。両日OPEN 11:00／START 11:45。",
    "roppongi-idolfes-tokyo-20270109": "1/9限定の番外編。OPEN 11:00／START 11:45（終演21:30予定）。23組以上のオープニングアクト。",
    "asiapopgirl-chiba-20270122": "1/22（金）・23（土）の2日間。1/22 OPEN 17:00／START 18:00、1/23 OPEN 15:00／START 16:00。出演 HANA・4EVE・BINI。",
    "herogate-tokyo-20270122": "1/22〜24の3日間。2ステージ制・無料観覧席あり（約7万人規模見込み）。公式タイムテーブル・時刻は後日発表。",
    "sidem-fbfes-chiba-20270123": "1/23・24の両日、昼夜2回公演ずつ（昼 OPEN 10:30／START 11:30、夜 OPEN 16:00／START 17:00）。8ユニット出演。",
    "hbc-idolfes-sapporo-20270211": "2/11（木・祝）札幌 Zepp Sapporo。OPEN 16:15／START 17:00。札幌・全国のアイドルが集結。",
    "lisani-tokyo-20270220": "2/20・21の2日間。両日OPEN 15:00／START 16:00（終演20:30予定）。17回目、全曲生バンド演奏。",
    "guitarjam-tokyo-20270306": "3/6・7 両国国技館。両日OPEN 12:30／START 14:00。全18組によるギター弾き語りフェス。",
    "mihoudai-tokyo-20270306": "3/6 新宿12会場サーキット。OPEN 11:30／START 12:00。第5弾出演者まで発表済み。",
    "anisama-fukuoka-20270313": "3/13・14 みずほPayPayドーム福岡。アニサマ初の九州開催。OPEN 13:30／START 15:00（終演20:00予定）。全27組。",
    "idorise-tokyo-20270313": "3/13・14 渋谷10会場アイドルサーキット。OPEN 9:00／START 10:00。",
    "rumblejag-aichi-20270313": "3/13・14 愛知スカイエキスポ。OPEN 10:00／START 11:00。パンク・ラウドフェス。",
    "tenjin-ontaq-fukuoka-20270313": "3/13・14 福岡天神8会場サーキット（14日は7会場）。OPEN 11:30／START 12:30。",
    "skyfes-okinawa-20270319": "3/19前夜祭・3/20〜21本祭。前夜祭OPEN 16:00／START 18:00、本祭両日OPEN 10:00／START 12:00（終演20:00予定）。",
    "megavegas-kobe-20270320": "3/20・21 神戸ワールド記念ホール。OPEN 10:30／START 12:00。Fear, and Loathing in Las Vegas主催。",
    "sanuki-kagawa-20270320": "3/20・21 高松市内7会場（有料6・無料1）サーキット。OPEN 11:00／START 11:30（パス交換10:30）。",
    "nigfes-tokyo-20270325": "3/25・26 かなでびあホール（東京都文京区）。2027年最初の3DAYS（3/24はNIG2027決勝）。出演者・時刻・チケットは後日発表（公式サイトは2026年の情報のみ掲載）。",
    "tohoku-idol-sendai-20270327": "3/27・28 仙台開催予定。公式サイトでは日付のみ公開（2027年の会場・時刻・チケット詳細は未公開）。",
    "central-yokohama-20270403": "4/3・4 横浜みなとみらい5会場を巡るフェス。リストバンド交換開場11:00／開演12:30。第1弾23組。",
    "gmosonic-saitama-20270403": "4/3・4 GMOアリーナさいたま。開催決定・会場のみ発表（出演者・時刻・料金は後日発表）。",
    "gooutjamboree-shizuoka-20270409": "4/9〜11 静岡・ふもとっぱらキャンプフェス。チケットは2泊3日・1泊2日・当日など各種（公式チケットページ参照）。",
    "deadpop-kawasaki-20270410": "4/10・11 川崎・東扇島東公園特設会場。OPEN 9:00／START 11:30。第1弾11組以上。",
    "synchronicity-tokyo-20270410": "4/10・11 渋谷の複数会場サーキット。OPEN／START 13:00（予定）。第3弾56組発表。",
    "jigorock-oita-20270417": "4/17 大分スポーツ公園で1日開催。OPEN 10:00／START 11:30。",
    "musicstadium-tokyo-20270417": "4/17・18 国立競技場。B'zが両日ヘッドライナー。OPEN 15:30／START 17:30。",
    "piafes-okinawa-20270417": "4/17・18 沖縄・宜野湾。Day1「琉球海遊祭」・Day2「琉球海音祭」。両日OPEN 13:00／START 14:00。",
    "arabaki-miyagi-20270424": "4/24・25 宮城・エコキャンプみちのく。OPEN 9:30／START 10:30。第1弾36組発表。",
    "triangle-fukuoka-20270424": "4/24・25 福岡シーサイドももち。OPEN 9:30／START 10:45。",
    "japanjam-chiba-20270501": "5/1〜4 千葉市蘇我スポーツ公園。OPEN 9:00／START 11:30（終演20:35予定）。第1弾26組発表。",
    "vivalarock-saitama-20270502": "5/2〜5 GMOアリーナさいたま4日間。OPEN 8:30／START 10:00（予定）。第1弾22組発表。",
    "kmc-kobe-20270504": "5/4・5 神戸 GLIONアリーナ神戸・TOTTEIパーク。OPEN 11:00／START 12:00。出演者は後日発表。",
    "kconjapan-chiba-20270507": "5/7〜9 幕張メッセ。KCON JAPAN公式X 2026-09-03発表基準。出演者・時刻・チケットは後日発表（公式サイトは2026年の情報のみ掲載）。",
    "comingkobe-kobe-20270509": "5/9 神戸メリケンパークのチャリティーイベント。入場無料（登録必要・会場募金）。開場・終演時刻は公式サイト未掲載（報道では10:00開場予定・18:30終演予定）。",
    "greenroom-yokohama-20270522": "5/22・23 横浜赤レンガ倉庫。第1弾12組発表（Blood Orangeの10年ぶり来日など）。時刻・チケットは後日発表。",
    "greenroom-kobe-20270529": "5/29・30 神戸メリケンパーク（初開催）。第1弾発表。時刻・チケットは後日発表。",
    "millionrock-kanazawa-20270605": "6/5・6 石川県産業展示館。OPEN 10:00／START 10:15（予定）。出演者は後日発表。",
    "sakaespring-nagoya-20270605": "6/5・6 名古屋・栄一帯の約18会場サーキット。約300組出演予定。時刻・チケットは後日発表。",
}


def load_festivals_events(today: datetime.date, now: datetime.datetime = None) -> list:
    """data/idol_festivals.json(2026.12~2027.06 확정 페스티벌 40건) → 카드용 이벤트 목록.

    원본 스키마는 idol_2027_h1_events.json 과 호환되며, 모든 엔트리에 format: "fes" 가
    명시돼 있다. city 슬러그(지역 필터·지도 질의·언어 표시용)와 venueQuery(영어 회장
    검색어)를 보존한다. end < today 인 일정·잘못된 날짜·중복 id 는 뺀다.
    """
    try:
        doc = load_json(FESTIVALS_PATH)
    except Exception:  # noqa: BLE001 - 파일이 없으면 이 묶음 없이 계속
        return []
    out, seen = [], set()
    for e in (doc.get("events") or []):
        if not isinstance(e, dict):
            continue
        eid = str(e.get("id") or "").strip()
        start = str(e.get("start") or "").strip()
        end = str(e.get("end") or start).strip()
        if not eid or not start or eid in seen or start > end:
            continue
        if (oshiste_event_end.ended_by_now(e, now) if now is not None
                else oshiste_event_end.ended_before_day(e, today)):
            continue
        try:
            day = datetime.date.fromisoformat(start)
            last = datetime.date.fromisoformat(end)
        except ValueError:
            continue
        seen.add(eid)
        artist_ko = str(e.get("artistKo") or e.get("artist") or "").strip()
        artist_ja = str(e.get("artistJa") or e.get("artist") or artist_ko).strip()
        tour_ko = str(e.get("titleKo") or artist_ko).strip()
        tour_ja = str(e.get("titleJa") or e.get("titleKo") or tour_ko).strip()
        venue_ko = str(e.get("venueKo") or "").strip()
        venue_ja = str(e.get("venueJa") or venue_ko).strip()
        open_t = str(e.get("openTime") or "").strip()
        start_t = str(e.get("startTime") or "").strip()
        if open_t and start_t:
            time_val = "OPEN %s / START %s" % (open_t, start_t)
        elif start_t:
            time_val = "START %s" % start_t
        elif open_t:
            time_val = "OPEN %s" % open_t
        else:
            time_val = "공식 안내 확인"
        note_ko = str(e.get("noteKo") or "").strip()
        note_ja = _FESTIVAL_NOTE_JA.get(eid) or ""
        if note_ko and not note_ja:
            note_ja = _gen_ja(note_ko) if has_ko(note_ko) else note_ko
        if not note_ko:
            note_ko = _H1_DEFAULT_NOTE_KO
            note_ja = note_ja or _H1_DEFAULT_NOTE_JA
        target = str(e.get("targetType") or "idol").strip().lower()
        if target not in TARGET_TYPES:
            target = "idol"
        cat = str(e.get("cat") or "oshi").strip()
        region = str(e.get("region") or "other").strip()
        city = str(e.get("city") or "").strip().lower()
        venue_query = str(e.get("venueQuery") or e.get("searchQuery") or "").strip()
        lineup = [str(x).strip() for x in (e.get("lineup") or []) if str(x).strip()]
        ev = {
            "id": eid,
            "cat": cat,
            "catLabel": str(e.get("catLabel") or CAT_LABEL.get(cat, cat)),
            "region": region,
            "regionLabel": str(e.get("regionLabel") or REGION_LABEL.get(region, "전국")),
            "city": city,
            "nook": bool(e.get("nook")),
            "artist": artist_ko,
            "artistJa": artist_ja,
            "tour": tour_ko,
            "tourJa": tour_ja,
            "venue": venue_ko,
            "venueJa": venue_ja,
            "venueQuery": venue_query,
            "start": start,
            "end": end,
            "dateLabel": str(e.get("dateLabel") or "%d.%d.%d" % (day.year, day.month, day.day)),
            "time": time_val,
            "ticketNote": note_ko,
            "ticketNoteJa": note_ja,
            "overlapNote": None,
            "stay": {"mode": "fixed", "checkin": start,
                     "checkout": (last + datetime.timedelta(days=1)).isoformat(),
                     "nights": (last - day).days + 1, "adults": 2},
            "searchQuery": str(e.get("searchQuery") or venue_query or venue_ko or "Japan").strip(),
            "search": " ".join(x for x in (artist_ko, artist_ja, tour_ko, tour_ja, venue_ko, venue_ja,
                                           str(e.get("regionLabel") or ""), city, start,
                                           str(e.get("catLabel") or ""), " ".join(lineup)) if x).lower(),
            "lineup": lineup,
            "targetType": target,
        }
        fmt = str(e.get("format") or "").strip().lower()
        if fmt in FORMAT_TYPES:
            ev["format"] = fmt
        if open_t:
            ev["openTime"] = open_t
        if start_t:
            ev["startTime"] = start_t
        price_ko = str(e.get("priceKo") or "").strip()
        if price_ko:
            ev["price"] = price_ko
            ev["price_ja"] = str(e.get("priceJa") or "").strip()
        turl = str(e.get("ticketUrl") or "").strip()
        if turl.startswith(("http://", "https://")):
            ev["ticketLinks"] = [{"label": "티켓", "url": turl}]
        src = str(e.get("sourceUrl") or "").strip()
        if src.startswith(("http://", "https://")):
            ev["detailUrl"] = src
        _copy_verified_offer_fields(e, ev)
        out.append(ev)
    out.sort(key=lambda x: (x["start"], x["id"]))
    return out


def _festival_covers_portal(ev: dict, festival_events: list) -> bool:
    """포털 자동 수집 이벤트가 공식 페스티벌 레코드와 같은 공연이면 True.

    포털은 날짜별·다른 시각(예: RADIO CRAZY 를 1일씩 START 10:00, 끝 12:00 가정)으로
    싣기 때문에, 날짜가 겹치고·회장 키 앞 6글자가 같고·공연명이 같거나 포함 관계면
    공식 페스티벌 레코드를 남기고 포털 쪽을 버린다.
    """
    if not isinstance(ev, dict) or not ev.get("portal"):
        return False
    start = str(ev.get("start") or "")
    end = str(ev.get("end") or start)
    vp = _venue_key(ev.get("venue") or "")[:6]
    title = str(ev.get("artist") or "")
    if not start or not vp or not title:
        return False
    for f in festival_events:
        fs = str(f.get("start") or "")
        fe = str(f.get("end") or fs)
        if not fs or start > fe or fs > end:
            continue
        if vp != _venue_key(f.get("venueJa") or f.get("venue") or "")[:6]:
            continue
        if (_title_similar(str(f.get("artistJa") or f.get("artist") or ""), title)
                or _title_similar(str(f.get("artist") or ""), title)):
            return True
    return False


def merge_festivals_events(events: list, festival_events: list):
    """기존 일정 + 확정 페스티벌을 (날짜+회장+공연명) 중복 제거로 합친다.

    기존 이벤트 id 와 겹치는 것도 버린다(같은 카드가 두 번 나오지 않게).
    공식 페스티벌 레코드와 같은 공연을 싣고 있는 포털 자동 수집 카드는 버린다.
    """
    portal_dup = 0
    if festival_events:
        kept_events = []
        for e in events:
            if _festival_covers_portal(e, festival_events):
                portal_dup += 1
                continue
            kept_events.append(e)
        events = kept_events
    seen = set()
    for e in events:
        seen.add((e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or "")))
    ids = {e.get("id") for e in events}
    out = list(events)
    kept = dropped = 0
    for e in festival_events:
        key = (e["start"], _venue_key(e.get("venue") or ""), _norm_name(e.get("artist") or ""))
        if key in seen or e.get("id") in ids:
            dropped += 1
            continue
        seen.add(key)
        ids.add(e.get("id"))
        out.append(e)
        kept += 1
    out.sort(key=lambda x: (x["start"], 1 if x.get("auto") else 0))
    return out, {"festivals_kept": kept, "festivals_dropped": dropped,
                   "portal_dup_removed": portal_dup}


# --------------------------------------------------------------------------- 공연 형식 (단독 · 합동 · 페스티벌)

FORMAT_TYPES = ("solo", "multi", "fes")
_FES_RE = re.compile(
    r"(?<![A-Za-z])(?:FES|FESTIVAL|ROCK|JAM|SONIC|CDJ|TIF)(?![A-Za-z])"
    r"|フェス|フェスティバル|ペス|페스|페스티벌", re.I)
_MULTI_RE = re.compile(
    r"対バン|대밴|合同|합동|サーキット|서킷|SHOW!\s*음악중심|CEREMONY|LAPOSTA|SideM\s*[×x]", re.I)
_SOLO_RE = re.compile(
    r"ワンマン|원맨|単独|단독|(?<![A-Za-z])SOLO(?![A-Za-z])|(?<![A-Za-z])TOUR(?![A-Za-z])|투어"
    r"|(?<![A-Za-z])CONCERT(?![A-Za-z])|콘서트|FAN\s*MEETING|FANMEETING|팬미팅|ENCORE|앙코르", re.I)


def _format_lineup(ev: dict) -> list:
    """형식 판정용 출연팀 목록. 라이브하우스 [ACT] 가 괄호 안 '/' 로 쪼개진 경우
    (첫 항목에 안 닫힌 '(' , 마지막 항목에 짝이 되는 ')')는 한 팀으로 되돌린다."""
    lu = [str(x).strip() for x in (ev.get("lineup") or []) if str(x).strip()]
    if len(lu) > 1:
        first_open = lu[0].count("(") + lu[0].count("（") > lu[0].count(")") + lu[0].count("）")
        last_close = lu[-1].count(")") + lu[-1].count("）") > lu[-1].count("(") + lu[-1].count("（")
        if first_open and last_close:
            return [" ".join(lu)]
    return lu


def event_format(ev: dict) -> str:
    """공연 형식 분류 — fes | multi | solo | ""(근거 부족).

    1) 페스티벌(fes): 제목·카테고리·메모에 FES/FESTIVAL/フェス/페스/ROCK/JAM/SONIC/CDJ/TIF 등.
    2) 합동(multi): 페스티벌이 아니면서 lineup 2팀 이상 또는 対バン·合同·サーキット·SHOW! 음악중심·CEREMONY·LAPOSTA 등.
    3) 단독(solo): 복수 팀 신호가 없고 lineup 이 정확히 1팀이거나 ワンマン·単独·SOLO·TOUR·CONCERT·팬미팅·ENCORE 등.
    4) 애매한 건은 빈 값("") — 억지로 분류하지 않는다.
    """
    explicit = str(ev.get("format") or "").strip().lower()
    if explicit in FORMAT_TYPES:
        return explicit  # 데이터에 명시된 형식이 최우선(예: 페스티벌 39건 format="fes")
    text = " ".join(str(x or "") for x in (ev.get("artist"), ev.get("tour"), ev.get("ticketNote"), ev.get("catLabel")))
    if _FES_RE.search(text):
        return "fes"
    lu = _format_lineup(ev)
    if _MULTI_RE.search(text) or len(lu) >= 2:
        return "multi"
    if _SOLO_RE.search(text) or len(lu) == 1:
        return "solo"
    return ""


# --------------------------------------------------------------------------- teams (성별·구분·장르·target_type)

TEAMS_PATH = os.path.join(BASE, "data", "idol_teams.json")
# 웹 파생 사본(모달용 idol_teams_web.json · 오시 보드용 idol_teams_index.json) — 매 동기화마다 자동 재생성.
TEAMS_WEB_PATH = os.path.join(BASE, "data", "idol_teams_web.json")
TEAMS_INDEX_PATH = os.path.join(BASE, "data", "idol_teams_index.json")
# 별칭 정규화 키 → 정본 정규화 키(team-card.js 출연 칩 랭킹 배지가 별칭 라벨도 정본 팀 배지를 찾게 한다).
TEAM_ALIAS_INDEX_PATH = os.path.join(BASE, "data", "team_alias_index.json")
TEAM_PROFILES_PATH = os.path.join(BASE, "data", "idol_team_profiles.json")

GENRE_TAGS = ("ロック", "ガールズロック", "アイドルロック", "かわいい系", "王道系", "エモ", "ダンス", "ボーカル")
GENRE_LABEL_KO = {"ロック": "록", "ガールズロック": "걸즈록", "アイドルロック": "아이돌록",
                  "かわいい系": "귀여운 계", "王道系": "왕도계", "エモ": "에모", "ダンス": "댄스", "ボーカル": "보컬"}
GENRE_RULES = (
    (re.compile(r"ガールズロック|ガールズバンド"), "ガールズロック"),
    (re.compile(r"アイドルロック"), "アイドルロック"),
    (re.compile(r"ロック(?!ス)|(?<![a-z])rock(?![a-z])", re.I), "ロック"),
    (re.compile(r"かわいい|可愛い|キュート|(?<![a-z])kawaii(?![a-z])", re.I), "かわいい系"),
    (re.compile(r"王道"), "王道系"),
    (re.compile(r"エモ|(?<![a-z])emo(?![a-z])", re.I), "エモ"),
    (re.compile(r"ダンス|(?<![a-z])dance(?![a-z])", re.I), "ダンス"),
    (re.compile(r"ボーカル|(?<![a-z])vocal(?![a-z])", re.I), "ボーカル"),
)
GENDER_NAME_RULES = (
    (re.compile(r"ガールズ|ガール(?![ー])|(?<![a-z])girls?(?![a-z])|少女|女子|女の子", re.I), "female"),
    (re.compile(r"ボーイズ|(?<![a-z])boys?(?![a-z])|boyz|男子|少年", re.I), "male"),
)
TARGET_TYPES = ("idol", "artist", "character", "celebrity")
# 2026-12-27 세나님 확정 — 아이돌이 아닌 아티스트로 분류하는 팀(정규화 이름 → target_type).
# 朝練ガールズ(3인조 힙합 유닛) · 哲誠(싱어송라이터·배우) 은 チーム DB 에서 artist(アーティスト) 로 고정한다.
TEAM_TARGET_OVERRIDES = {
    _norm_name("朝練ガールズ"): "artist",
    _norm_name("哲誠"): "artist",
    _norm_name("BLUE ENCOUNT"): "artist",   # 록 밴드인데 character 로 들어와 있던 것 정정(2026-12-28)
    # 2026-12-28 비아이돌 전수 감사(audit-non-idol) — 아이돌인데 artist 로 잘못 박힌 팀을 idol 로 복구
    **{_norm_name(n): "idol" for n in (
        "FRUITS ZIPPER", "CANDY TUNE", "SWEET STEADY", "CUTIE STREET", "BEYOOOOONDS",
        "乃木坂46", "Juice=Juice", "iLiFE!", "ME:I", "Number_i",
    )},
    # 2026-12-28 세나님 캡처(IMG_5485~5487 · IMG_5488) — 성우·솔로 가수(声優・歌手)는 아이돌이 아니다.
    # 鶴野有紗 · 実波真白 · 濵川明那 = KoeLaLa Vol.5(성우 카라오케 이벤트 · MsmileBOX渋谷) 출연 성우
    # (青二プロ · ホーリーピーク · スターダスト声優부) · 東雲はる = 성우·스트리머·솔로 가수(脱出ゲーム×LIVE 이벤트).
    # 柊優花 = 声優·歌手(같은 脱出ゲーム 이벤트에 '（声のみ）' 주석으로 출연 → 주석을 떼면 이 이름).
    **{_norm_name(n): "artist" for n in (
        "鶴野有紗", "実波真白", "濵川明那", "東雲はる", "柊優花",
    )},
    # 2026-12-28 아카네 전수 QA(akane_qa_20261228.csv) 확정 — 「지하 팀 제외/재분류 추천」 33팀 중
    # 성우·제작진·밴드·DJ·MC 는 지하아이돌이 아니다 → target_type=artist (기존 artist 배지 규칙 그대로).
    # · DJ·MC 7: DJ EVANGELION · DJ Noriken · DJ Shimamura · DJシーザー · DJダイノジ · DJ和 · DJ後藤まりこ
    # · 밴드·아티스트 6: Days,near LAND · 電脳ヒメカ · DeNeel · Lavt · NEE · muque
    # · 성우·제작진 17: 吉武千颯 · 中井和哉 · 入野自由 · 古川慎 · 大橋誉志光 · 天﨑滉平 · 小澤亜李 · 川島零士 ·
    #   斉藤壮馬 · 緑川光 · 蒼井翔太 · 豊永利行 · 近藤孝行 · 野島健児 · 野島裕史 · 阪口大助 · 雨宮天
    **{_norm_name(n): "artist" for n in (
        # DJ·MC
        "DJ EVANGELION", "DJ Noriken", "DJ Shimamura", "DJシーザー", "DJダイノジ", "DJ和", "DJ後藤まりこ",
        # 밴드·아티스트
        "Days,near LAND", "電脳ヒメカ", "DeNeel", "Lavt", "NEE", "muque",
        # 성우·제작진
        "吉武千颯", "中井和哉", "入野自由", "古川慎", "大橋誉志光", "天﨑滉平", "小澤亜李", "川島零士",
        "斉藤壮馬", "緑川光", "蒼井翔太", "豊永利行", "近藤孝行", "野島健児", "野島裕史", "阪口大助", "雨宮天",
    )},
    # 2026-12-28 아카네 전수 QA(akane_qa_20261228.csv) '확인 필요' 팀 49건 중 확정 —
    # 메이저 아이돌 8팀: 대형 소속·데뷔 확인(소니·STARTO·HYBE·스타더스트·에이벡스·BMSG 등) → target_type=idol
    **{_norm_name(n): "idol" for n in (
        "FRUITS ZIPPER", "Snow Man", "Aぇ! group", "HANA(B-RAVE所属ガールズグループ)",
        "ILLIT", "乃木坂46", "超ときめき♡宣伝部", "ももいろクローバーZ",
    )},
    # 밴드·솔로 아티스트·성우·DJ 11(아이돌 아님 — 공식 소스 확인) → target_type=artist
    # · 前澤(@maezawa_lab)=DJ·작곡가 · 前田佳織里=성우(아뮤즈) · ウルトラ寿司ふぁいやー=6인조 밴드
    # · JILUKA=비주얼계 메탈 밴드(DPR JAPAN) · サカナクション=록 밴드 · すごいバンド名にしたかった。=록 밴드
    # · Goo Goo Goo=록 밴드(OST 주석 '(O.A)' 제거) · Jo(ex.SOLZICK)=솔로 아티스트(옛 SOLZICK)
    # · ハヤシケイ=싱어송라이터·보카로P(HOMING ECHO) · 三島想平=뮤지션(cinema staff)·사운드 프로듀서
    # · 大石裕太郎=솔로 싱어송라이터
    **{_norm_name(n): "artist" for n in (
        "前澤(@maezawa_lab)", "前田佳織里", "ウルトラ寿司ふぁいやー", "JILUKA", "サカナクション",
        "すごいバンド名にしたかった。", "Goo Goo Goo", "Jo(ex.SOLZICK)",
        "ハヤシケイ", "三島想平", "大石裕太郎",
    )},
    # 2026-12-28 T-402 세나님 제보 정리 — V계 록 밴드 5팀(아이돌 아님, 공식 소스 확인) → target_type=artist.
    # · ジグソウ = 4인조 비주얼계 밴드(2018년 결성 · 도쿄 · https://jigsaw-official.jp/ · 공식 X @jigsaw_offi)
    # · 月時雨に花束を = 비주얼계 라우드계 밴드(2025-07-20 池袋BlackHole 始動 · 공식 X @tksg_info · Vo.紗七/Gt.竜哉/Ba.Ryuji/Dr.兎麻呂)
    # · FUR = 5인조 비주얼계 밴드(2026-05-28 デビュー · https://fur-official.com/ · 공식 X @FUR_OFFICIAL_X)
    # · 蜈蚣(Mukade) = 도쿄 비주얼계 밴드(メンヘラ系 · 2026-05 活動開始 · 공식 X @Status_Unknown4)
    # · ミスイ = 5인조 비주얼계 록 밴드(2019 結成 · 컨셉 「弱」 · https://www.misui-official.com/ · 공식 X @misui_official)
    **{_norm_name(n): "artist" for n in (
        "ジグソウ", "月時雨に花束を", "FUR", "蜈蚣", "ミスイ",
    )},
    # 2026-12-29 유키 P1 622팀 공식 X 조회(batch1 227 + batch2 395) 확정 — 비아이돌 137팀 → target_type=artist.
    # 성우·무대배우·밴드·솔로 아티스트·가수·작곡가·코미디언·진행자 등(공식 X 프로필로 확인, 아이돌 팀 아님).
    **{_norm_name(n): "artist" for n in (
        "山﨑悠稀", "楠世蓮", "中西真唯", "中野貴文", "久下恭平", "佐々木太一", "佐川大樹", "加藤瞳", "堀内まり菜", "堀田竜成", "増本祥子", "岩本友樹", "川隅美慎",
        "平原ゆか", "後藤楓", "掛川僚太", "星璃", "服部武雄", "松田彩希", "梅原サエリ", "植野祐美", "榊原徹士", "氏家蓮", "登野城佑真", "花崎那奈", "長月明日香",
        "高見彩己子", "黒崎澪", "白城もえの", "大滝紗緒里", "新田恵海", "西本りみ", "伊達さゆり", "愛内里菜", "斉藤朱夏", "T.M.P", "THE 南無ズ", "ValhallA",
        "おくみずき", "クレヨンゆーち", "ヒゲと味噌汁", "三谷綾子", "中川翔子", "天音みほ", "碧葉リア", "長谷川瑞", "PALETT3♥︎", "REDROCK", "あわつまい",
        "ライブレボルト", "一本鎗希華", "七海とろろ", "中川梨花", "中村裕香里", "中野あいみ", "大西亜玖璃", "宮永薫", "小泉萌香", "小菅怜衣", "岩倉あずさ", "岸谷香",
        "来栖りん", "松村芽久未", "柏木椎名", "楡井希実", "沖田あすか", "清水凜", "湯田陽花", "甲斐千尋", "矢島美音", "石井陽菜", "菅叶和", "葉山風花", "西田有愛",
        "ETERNAL BLUE", "三宅美羽", "佐々木琴子", "内田彩", "内田秀", "小茅楓", "指出毬亜", "月音こな", "村上奈津実", "林鼓子", "櫻井陽菜", "法元明菜",
        "田中ちえ美", "相良茉優", "矢野妃菜喜", "逢田梨香子", "進藤あまね", "里浜千晴", "野中ここな", "飯田里穂", "鬼頭明里", "2027 SHOW! 음악중심 in JAPAN",
        "AiLi", "BLAZE", "CASCADE", "Heartbeat Ensemble", "Liyuu(黎獄)", "Pile", "SAKANAMON", "SAWA", "Stardust Revue",
        "The Benjamin", "UNiTiUM", "yesAND", "アルステイク", "オズワルド", "オワリズム弁慶", "ペイトン尚未", "伊波杏樹", "伊藤俊介(オズワルド)", "伊藤彩沙",
        "佐咲紗花", "吉河順央", "宮崎歩", "宮永紗良", "小山百代", "小峯愛未", "小林愛香", "岬なこ", "巻野椿", "木嶋仁美/午前0時のWARUAGAKI", "榊原大", "汐入あすか",
        "畠中悠(オズワルド)", "白昼夢", "石ダテコー太郎", "神井花音", "藤原いくろう", "西明日香", "谷本貴義", "遠藤璃菜", "高槻かなこ", "齋藤亜里菜",
    )},
    # 2026-12-29 같은 조회 — 러브라이브! 캐릭터/성우 유닛 4팀 → target_type=character.
    **{_norm_name(n): "character" for n in (
        "蓮ノ空女学院スクールアイドルクラブ", "虹ヶ咲学園スクールアイドル同好会", "Aqours", "Liella!",
    )},
}
# 2026-12-28 세나님 확정 — 아이돌이 아닌 록·메탈·일반 밴드·솔로·성우 등은 category 까지 "artist" 로 분리한다.
# (기본값 underground 가 붙어 팀 카드에 '地下' 배지가 함께 뜨던 문제) 감사 보고서의 확실한 비아이돌만 정확 일치로 적는다.
TEAM_CATEGORY_OVERRIDES = {
    _norm_name(n): "artist" for n in (
        # 밴드
        "04 Limited Sazabys", "Age Factory", "coldrain", "SiM", "HEY-SMITH", "10-FEET",
        "マキシマム ザ ホルモン", "SUPER BEAVER", "BLUE ENCOUNT", "THE ORAL CIGARETTES", "KANA-BOON",
        "Mrs. GREEN APPLE", "四星球", "マカロニえんぴつ", "Dannie May", "NELKE",
        "トップシークレットマン", "ネクライトーキー",
        # 솔로·유닛·버추얼
        "MISIA", "Ayumu Imazu", "CHiCO with HoneyWorks", "LiSA", "きゃりーぱみゅぱみゅ", "ちゃんみな", "初音ミク",
        # 성우 (2026-12-28 캡처 IMG_5485~5488) — KoeLaLa Vol.5 성우 3인 + 東雲はる · 柊優花(声のみ)
        "鶴野有紗", "実波真白", "濵川明那", "東雲はる", "柊優花",
        # 2026-12-28 아카네 전수 QA 확정 33팀 — DJ·MC 7 · 밴드·아티스트 6 · 성우·제작진 17 (category 도 artist)
        "DJ EVANGELION", "DJ Noriken", "DJ Shimamura", "DJシーザー", "DJダイノジ", "DJ和", "DJ後藤まりこ",
        "Days,near LAND", "電脳ヒメカ", "DeNeel", "Lavt", "NEE", "muque",
        "吉武千颯", "中井和哉", "入野自由", "古川慎", "大橋誉志光", "天﨑滉平", "小澤亜李", "川島零士",
        "斉藤壮馬", "緑川光", "蒼井翔太", "豊永利行", "近藤孝行", "野島健児", "野島裕史", "阪口大助", "雨宮天",
        # 2026-12-28 T-402 세나님 제보 정리 — V계 록 밴드 5팀(위 TEAM_TARGET_OVERRIDES 와 같은 팀)
        "ジグソウ", "月時雨に花束を", "FUR", "蜈蚣", "ミスイ",
        # 2026-12-28 자동 동기화(HY SKY Fes 2027 출연)로 target_type 이 artist 가 된 보컬 그룹 ゴスペラーズ —
        # category 가 underground 로 남아 'artist 팀 地下 배지 금지' 가드(test_oshiste_artist_badge)가 실패해 artist 로 맞춘다.
        "ゴスペラーズ",
    )
}
# 2026-12-28 감사 — 「地下 | キャラクター」로 잘못 붙던 캐릭터·애니송 팀은 underground 를 해제한다(category null).
# (2026-12-29 라운드7 — i☆Ris 는 声優アイドル 유닛으로 확인돼 아래에서 category=major·target_type=idol 로 옮긴다.)
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): None for n in (
    "FLOW", "angela", "PENGUIN RESEARCH", "Poppin'Party", "いきづらい部！",
    "プリキュアシンガーズ", "夏川椎菜", "夢限大みゅーたいぷ", "青木陽菜",
)})
# 2026-12-28 아카네 전수 QA '확인 필요' 팀 49건 확정 —
# 메이저 아이돌 8팀은 category=major (underground 배지 해제), 비아이돌 11팀/아티스트는 category=artist.
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "major" for n in (
    "FRUITS ZIPPER", "Snow Man", "Aぇ! group", "HANA(B-RAVE所属ガールズグループ)",
    "ILLIT", "乃木坂46", "超ときめき♡宣伝部", "ももいろクローバーZ",
)})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in (
    "前澤(@maezawa_lab)", "前田佳織里", "ウルトラ寿司ふぁいやー", "JILUKA", "サカナクション",
    "すごいバンド名にしたかった。", "Goo Goo Goo", "Jo(ex.SOLZICK)",
    "ハヤシケイ", "三島想平", "大石裕太郎",
)})
# 2026-12-29 유키 P1 622팀 공식 X 조회 확정 — 비아이돌 137팀 category 도 artist (地下 배지 제거).
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in (
    "山﨑悠稀", "楠世蓮", "中西真唯", "中野貴文", "久下恭平", "佐々木太一", "佐川大樹", "加藤瞳", "堀内まり菜", "堀田竜成", "増本祥子", "岩本友樹", "川隅美慎",
    "平原ゆか", "後藤楓", "掛川僚太", "星璃", "服部武雄", "松田彩希", "梅原サエリ", "植野祐美", "榊原徹士", "氏家蓮", "登野城佑真", "花崎那奈", "長月明日香",
    "高見彩己子", "黒崎澪", "白城もえの", "大滝紗緒里", "新田恵海", "西本りみ", "伊達さゆり", "愛内里菜", "斉藤朱夏", "T.M.P", "THE 南無ズ", "ValhallA",
    "おくみずき", "クレヨンゆーち", "ヒゲと味噌汁", "三谷綾子", "中川翔子", "天音みほ", "碧葉リア", "長谷川瑞", "PALETT3♥︎", "REDROCK", "あわつまい",
    "ライブレボルト", "一本鎗希華", "七海とろろ", "中川梨花", "中村裕香里", "中野あいみ", "大西亜玖璃", "宮永薫", "小泉萌香", "小菅怜衣", "岩倉あずさ", "岸谷香",
    "来栖りん", "松村芽久未", "柏木椎名", "楡井希実", "沖田あすか", "清水凜", "湯田陽花", "甲斐千尋", "矢島美音", "石井陽菜", "菅叶和", "葉山風花", "西田有愛",
    "ETERNAL BLUE", "三宅美羽", "佐々木琴子", "内田彩", "内田秀", "小茅楓", "指出毬亜", "月音こな", "村上奈津実", "林鼓子", "櫻井陽菜", "法元明菜",
    "田中ちえ美", "相良茉優", "矢野妃菜喜", "逢田梨香子", "進藤あまね", "里浜千晴", "野中ここな", "飯田里穂", "鬼頭明里", "2027 SHOW! 음악중심 in JAPAN",
    "AiLi", "BLAZE", "CASCADE", "Heartbeat Ensemble", "Liyuu(黎獄)", "Pile", "SAKANAMON", "SAWA", "Stardust Revue",
    "The Benjamin", "UNiTiUM", "yesAND", "アルステイク", "オズワルド", "オワリズム弁慶", "ペイトン尚未", "伊波杏樹", "伊藤俊介(オズワルド)", "伊藤彩沙",
    "佐咲紗花", "吉河順央", "宮崎歩", "宮永紗良", "小山百代", "小峯愛未", "小林愛香", "岬なこ", "巻野椿", "木嶋仁美/午前0時のWARUAGAKI", "榊原大", "汐入あすか",
    "畠中悠(オズワルド)", "白昼夢", "石ダテコー太郎", "神井花音", "藤原いくろう", "西明日香", "谷本貴義", "遠藤璃菜", "高槻かなこ", "齋藤亜里菜",
)})
# 2026-12-29 같은 조회 — 러브라이브! 캐릭터 유닛 4팀은 underground 해제(category null).
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): None for n in (
    "蓮ノ空女学院スクールアイドルクラブ", "虹ヶ咲学園スクールアイドル同好会", "Aqours", "Liella!",
)})
# 2026-12-29 라운드4 스캔 — 명백 비아이돌 100팀 → target_type=artist · category=artist.
# 근거: OTOTOY 장르 태그(비-Idol: Rock/Pop/HipHop/Anime·Voice Actor/Jazz/Classical) 72팀 +
#       OTOTOY 장르 빈칸 중 밴드·싱어·성우·탤런트·그라비아·코스프레 모델 등 명백 비아이돌 28팀 +
#       공식 사이트·X bio로 확인된 개인(フェチフェス 출연자·무대배우·성우·AV 배우·메이드카페 등).
# 보수 제외 16팀(アイドルイベント 접점 큼/동명이인/버추얼 아이돌): スウィーティ！·人人オピトピア·グラビティ·
#   ハタガヤシロメ·センチネル·イロムク·Aぇ! group·まりなす·アイデス·Unity·Jewel·あまね·momoca·Mio·Shun·北林楓.
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in (
        "真白ゆう", "桃山えりか", "心愛ちのん", "ひさし", "とにかく見せない鈴木", "東雲りか", "MAHO", "しおん共和国",
        "melty", "めるにゃん", "みりあち", "松岡奈々", "さやぴ", "shino.no.me", "東堂とも", "鳥海かう",
        "小林梓", "汐月しゅう", "有野いく", "三田麻央", "シャバダバふじ", "真木今日子", "美泉咲", "砂利BoyZ",
        "久遠", "アルルカン", "HoneyHoney", "Eye", "アズマックス", "山根綺", "HIDE", "picco",
        "をとは", "健やかなる子ら", "健屋花那", "杏里", "楠田敏之", "29+dimensioN.", "ACME", "Akira",
        "Azami", "DIS:ORDER", "DIVIBE", "DazzlingBAD", "ELLIE", "ERA", "FRAGILE", "HE",
        "LYNX", "MAO", "ORCALAND", "OWL", "R1cefarm", "Ray_Oh", "Rons week", "THE GAME SHOP",
        "WOMCADOLE", "akiko", "hakua.", "mahina", "mzsrz", "zen", "あっこゴリラ", "パスカルズ",
        "ペルシカリア", "ワンショット", "七尾旅人", "前澤", "哀と凛人の無所属", "安月名莉子", "小林清美", "時速36㎞",
        "毒針", "水中、それは苦しい", "知久寿焼", "突然段ボール", "終生、顔を成し。", "Rorschach.inc", "三木眞一郎", "ORSEAS",
        "Redo", "大阪紅牛會", "澁谷梓希", "能登麻美子", "ANTHEM", "ANYDOUBT", "AYUKA", "CANTOY",
        "Cuckoo(クーク)", "FUNA", "NON BRAINER", "What at lazz", "ZipOut", "にゃんにゃん倶楽部", "サイモンガー・モバイル", "佐倉絆",
        "宮内タカユキ", "桃白美沙", "比留川マイ", "羅刹",
)})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in (
        "真白ゆう", "桃山えりか", "心愛ちのん", "ひさし", "とにかく見せない鈴木", "東雲りか", "MAHO", "しおん共和国",
        "melty", "めるにゃん", "みりあち", "松岡奈々", "さやぴ", "shino.no.me", "東堂とも", "鳥海かう",
        "小林梓", "汐月しゅう", "有野いく", "三田麻央", "シャバダバふじ", "真木今日子", "美泉咲", "砂利BoyZ",
        "久遠", "アルルカン", "HoneyHoney", "Eye", "アズマックス", "山根綺", "HIDE", "picco",
        "をとは", "健やかなる子ら", "健屋花那", "杏里", "楠田敏之", "29+dimensioN.", "ACME", "Akira",
        "Azami", "DIS:ORDER", "DIVIBE", "DazzlingBAD", "ELLIE", "ERA", "FRAGILE", "HE",
        "LYNX", "MAO", "ORCALAND", "OWL", "R1cefarm", "Ray_Oh", "Rons week", "THE GAME SHOP",
        "WOMCADOLE", "akiko", "hakua.", "mahina", "mzsrz", "zen", "あっこゴリラ", "パスカルズ",
        "ペルシカリア", "ワンショット", "七尾旅人", "前澤", "哀と凛人の無所属", "安月名莉子", "小林清美", "時速36㎞",
        "毒針", "水中、それは苦しい", "知久寿焼", "突然段ボール", "終生、顔を成し。", "Rorschach.inc", "三木眞一郎", "ORSEAS",
        "Redo", "大阪紅牛會", "澁谷梓希", "能登麻美子", "ANTHEM", "ANYDOUBT", "AYUKA", "CANTOY",
        "Cuckoo(クーク)", "FUNA", "NON BRAINER", "What at lazz", "ZipOut", "にゃんにゃん倶楽部", "サイモンガー・モバイル", "佐倉絆",
        "宮内タカユキ", "桃白美沙", "比留川マイ", "羅刹",
)})
# 2026-12-29 라운드5 스캔 — 비아이돌 22팀 → target_type=artist · category=artist.
# OTOTOY 빈 장르 120건 재검증에서 artist_confirmed 18팀 + 재확인 artist 확정 4팀(人人オピトピア·イロムク·ハタガヤシロメ·センチネル).
# 랭킹 데이터(data/idol_member_followers.json)와 겹침 0 확인.
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in (
        "ug", "あやぽんず＊", "End Paloma", "MaoMao", "Reptile", "Ryosuke", "TOMOYA", "Tokyoかけひき倶楽部", "Ura",
        "WAVER", "XCODE", "fui", "ya!ya?", "yuya", "しぇれん", "べりー", "ベアディーコリー", "夕月",
        "人人オピトピア", "イロムク", "ハタガヤシロメ", "センチネル",
)})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in (
        "ug", "あやぽんず＊", "End Paloma", "MaoMao", "Reptile", "Ryosuke", "TOMOYA", "Tokyoかけひき倶楽部", "Ura",
        "WAVER", "XCODE", "fui", "ya!ya?", "yuya", "しぇれん", "べりー", "ベアディーコリー", "夕月",
        "人人オピトピア", "イロムク", "ハタガヤシロメ", "センチネル",
)})
# 2026-12-29 라운드6 스캔 — 비아이돌 high 180팀 → target_type=artist · category=artist.
# ja.wikipedia 첫 문장(밴드·싱어송라이터·성우·배우·개그맨·연가가수·작곡가·무용·오케스트라 등)으로 확인한
# 동일 표제 문서 164팀 + redirect/동음이의 문서 확인 16팀. STARTO/메이저 아이돌(Aぇ! group·Hey! Say! JUMP·
# Number_i·ACEes·&TEAM·King & Prince·EBiDAN TOKYO·乃木坂46 등)·純烈·ILLIT 는 제외(미변경).
# 랭킹 데이터(data/idol_member_followers.json) 겹침 0 확인.
ROUND6_ARTIST_HIGH = (
        "AiRI", "Aiobahn", "Ado", "13.3g", "ChouCho",
        "BabyKingdom", "Conton Candy", "DayRe:", "HINONABE", "KOTOKO",
        "JESTIVAL", "Hi-Fi Un!corn", "IneedS", "LINDBERG", "Motsu",
        "MOSAIC.WAV", "Machico", "MAYSON's PARTY", "Nikoん", "SLIGHT SLAPPERS",
        "SAKURAI", "THE NEUTRAL", "THE NEATBEATS", "TOKYO流星群", "Yohei Nakamura",
        "TCクラクション", "TEAM近藤", "TETORA", "UtaKata", "The Number Zero",
        "Yunomi", "上杉輝", "丸岡和佳奈", "今夜も星が綺麗", "佐久間友理",
        "人間横丁", "伊藤舞音", "三浦魁", "名塚佳織", "南條愛乃",
        "原田千栄", "兎味ペロリナ", "加藤ミリガン", "内山悠里菜", "各務華梨",
        "前田有加里", "叶矢りか", "倉丸莉子", "堺雅人", "天童よしみ",
        "坂本冬美", "大森俊之", "大橋彩香", "大塚紗英", "夢乃ゆき",
        "坂泰斗", "城崎桃華", "宮島咲良", "安済知佳", "安里勇哉",
        "小岩井ことり", "奥野香耶", "守屋亨香", "宮島小百合", "小原莉子",
        "小坂井祐莉絵", "小原好美", "安倍彩野夏", "小川華果", "島袋寛子",
        "広石武彦", "小池雅也", "小野賢章", "島﨑信長", "山本綾",
        "市ノ瀬加那", "幸村恵理", "小虎", "小林私", "希水しお",
        "岡村明香", "小日向美香", "小松海佑", "川石奈奈", "愛美",
        "星咲花那", "成田道行", "朝倉世界一", "栗林みな実", "柏森進",
        "木ノ下ゆり", "有森聡美", "梅原裕一郎", "東城咲耶子", "有沢澪風",
        "桜井雅斗", "村上まなつ", "柴田茉莉", "森山良子", "氏原ワタル",
        "水森かおり", "森田遊", "河井克夫", "橘美來", "海老車",
        "櫻井孝宏", "森田理紗子", "渡辺美里", "相羽あいな", "田中有紀",
        "澤田真里愛", "相川奏多", "澤村光彩", "石川さゆり", "矢井田瞳",
        "秋奈", "福山沙織", "稗田寧々", "緒方佑奈", "立花日菜",
        "終活クラブ", "細川美菜子", "しりあがり寿", "かわいしのぶ", "おべんとばこ",
        "そいつどいつ", "ちゃくら", "ぼっちぼろまる", "アルカラ", "オラキオ",
        "わっきゃい", "ストレイテナー", "クリトリック・リス", "シロハタ", "セプテンバーミー",
        "ヒカシュー", "ヒトリエ", "ファイヤーサンダー", "ドラマ☆麺", "羽生生純",
        "芦田愛菜", "ラブリーサマーちゃん", "プーケットマーケット", "ポップしなないで", "ミニマムジーク",
        "ヤッホイ", "群青団地", "酒井藍", "藤本彩花", "茜音愛",
        "藤寺美徳", "衣笠晴香", "鈴木奈穂子", "金光宣明", "顔田顔彦",
        "駒形友梨", "鈴木亜美", "飯塚麻結", "金の国", "阿部寿世",
        "金澤TKCファクトリー", "鬼怒無月", "黒木ほの香", "鳴島萌華", "HoneyWorks",
        "LM.C", "TRF", "ULTRA-PRISM", "WOLF HOWL HARMONY from EXILE TRIBE", "幽閉サテライト",
        "少女フラクタル", "日本センチュリー交響楽団", "ダイナマイトしゃかりきサ〜カス", "セックスマシーン!!", "高取ヒデアキ and Big Band Z",
        "和田唱", "秋葉正志", "坂田光", "Rita", "騎田悠暉",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND6_ARTIST_HIGH})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND6_ARTIST_HIGH})
# 2026-12-29 라운드7 스캔 — メジャー/地下 배지 정합화(tier_badge_audit.json).
# 모달 배지는 idol_teams.json 의 category, 랭킹 배지는 idol_member_followers.json 의 tier(화이트리스트
# MAJOR_TEAM_NAMES)에서 나와 서로 어긋나던 팀들을 한 소스로 맞춘다.
#  · A 7팀(이미 tier=major) · C 10팀(ハロプロ 7 · Hey! Say! JUMP · iLiFE! · 高嶺のなでしこ) · i☆Ris:
#    category underground/null → major (C·i☆Ris 는 sync_member_followers.MAJOR_TEAM_NAMES 에도 추가).
#  · E 3팀(FRUITS ZIPPER·乃木坂46·超ときめき♡宣伝部): teams 는 이미 major, profile 만 구버전이라 profile 도 동기화.
#  · i☆Ris: 声優アイドル 유닛(エイベックス×81プロデュース · 2012-11-07 DIVE II entertainment 데뷔) — character → idol,
#    category null → major (エイベックス 메이저 레이블).
ROUND7_MAJOR_CATEGORY = (
    "≠ME", "≒JOY", "CUTIE STREET", "SWEET STEADY", "AKB48", "STU48", "私立恵比寿中学",
    "モーニング娘。'27", "アンジュルム(ex.スマイレージ)", "Juice=Juice", "つばきファクトリー",
    "BEYOOOOONDS", "OCHA NORMA", "ロージークロニクル", "Hey! Say! JUMP", "iLiFE!", "高嶺のなでしこ",
    "i☆Ris",
)
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "major" for n in ROUND7_MAJOR_CATEGORY})
TEAM_TARGET_OVERRIDES[_norm_name("i☆Ris")] = "idol"
# 2026-12-31 세나님 확정 #119981 — 지하 TOP25(IMG_5577~5579) 점검에서 「僕が見たかった青空」이 地下(underground) 배지로
#  들어가 있던 것을 발견. 秋元康 프로듀스 · 乃木坂46 공식 라이벌 메이저 그룹(소속 avex trax) → major 로 교정.
#  자동 싱크가 프로필을 다시 써도 地下 로 되돌아가지 않게 TEAM_CATEGORY_OVERRIDES 에도 둔다.
TEAM_CATEGORY_OVERRIDES[_norm_name("僕が見たかった青空")] = "major"
# 2026-12-29 라운드7 스캔 — 신규 비아이돌 +28팀(라이브하우스 일정의 퍼포머 오추출) + artist medium 8팀 → artist.
#  · +28: MATS LEVEN JAPAN SOLO SHOW 2027 5팀 · アメリカ村DROP 0107 NO ALCOHOL TO DIE 23팀(밴드·DJ·코미디 등).
#  · medium 8: 純烈 · 星川サラ · ONIGAWARA · 稲場愛香 · 矢口真里 · KAJI · 日髙大介 · 矢野了平
#    (ja.wikipedia 첫 문장 8/8 비아이돌 확인 — 2026-12-29 재확인).
# 랭킹 데이터(data/idol_member_followers.json)와 겹침 0 확인. A-beck→AIBECK 별칭은 오탐 의심으로 보류 유지.
ROUND7_ARTIST_NEW = (
    "Jien Takahashi", "Mats Leven", "Kohta", "Kota Mikawa", "Ollie Bernstein",
    "<BAND>チャミラビッツ", "DJ ナツキ・オバナ", "DJ 筋肉", "JUU", "OMANKO MANKO Ⅱ", "UxMxE(DROP)",
    "tanki∞machi", "your the END", "ごま油師匠&マッチョ高倉", "せりな。", "だいそん(来れたら来る)",
    "ちびっ子ひろし(BOT)", "ちんぽーず", "アイドルマネージャー恭平", "タイキマタマックス",
    "ペロペロ！おきゃん玉！", "ポセイドン奥田", "マツモ・デラックス", "ラルクアンディシエル",
    "ロットンぽいグラフティー <SHOW CASE> ハイサイ大阪", "天髙恵咲fr.北新地",
    "山口健人(猥談) <DJ>たにちゃんのおことばbot", "輝 from キングダム",
)
ROUND7_ARTIST_MEDIUM = ("純烈", "星川サラ", "ONIGAWARA", "稲場愛香", "矢口真里", "KAJI", "日髙大介", "矢野了平")
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND7_ARTIST_NEW + ROUND7_ARTIST_MEDIUM})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND7_ARTIST_NEW + ROUND7_ARTIST_MEDIUM})
# 2026-12-29 라운드8 스캔 — 비아이돌 밴드 83팀(밴드·커버밴드 기획 7공연 라인업) + ECLAT Vol.2 댄서 12명 → artist.
#  · 밴드 83: さるハゲロックフェスティバル'27 16 · 〈15周年〉音楽忘年会OME 14 · ガチムチメタルファイヤー 百合色 Vol.122 11 ·
#    サンカクロック26 12 · かずき企画 11 · 阪神ジョイントフェス 2027 12 · あにそんしぃくえんす vol.42 7
#    — 전원 빈 idol 팀 · 각 1공연만 출연(다른 공연 0건 확인).
#  · ECLAT: ECLAT Vol.1/2(世界館) 댄스 쇼케이스 라인업 12명 — 아이돌 서킷이 아니다.
#  · 랭킹 데이터(data/idol_member_followers.json) 겹침 0 · do_not_reclassify_real_idol(ACEes·Aぇ! group·Hey! Say! JUMP·
#    Number_i·ILLIT·4EVE·BINI·HANA·EBiDAN TOKYO·Lienel·DIALOGUE＋·iLOUZ·つぶつぶ★DOLL) 0건 확인.
ROUND8_BAND_ARTIST = (
    "THE BIG CITY", "あやめにきりぎりす", "あんじゃいはじめ（安齋肇）", "こまっちゃハンパ（梅津和時、ほか）", "ウィリアム・H・メイシーズ", "ザ・スリーメン", "バカ酒場",
    "バナナシスターズ", "ホットグリグリケーキ", "ボクデス", "ヤギハギ", "三浦カズー", "大人計画 別邸 Produced by 松尾スズキ", "深田晃司（映画監督）",
    "親戚（しりあがり寿、ほか）", "野獣のリリアン", "A-beck", "ALM", "AMOGEN", "AYM", "BOOGIE DANCE", "DOSHILOWT", "JANKEN BATTLE",
    "LIMITED", "OMENDY", "[STAGE] Spot LIGHT+", "☆比花ギャルズ☆", "おけた", "イブニング息子。", "焼酎芋ロックスJr.",
    "BonusTrack (as ANTHRAX)", "Cycle of 5th (オリジナル)", "Politic Toads (as CREAM)", "ふぃるすふれっと (オリジナル ソロ",
    "ふぃるすふれっと (オリジナル ソロ ユニット)",  # 2026-12-31: 괄호 안 '/' 분리 수정 뒤 합쳐진 정식 표기
    "ろぶロックWS編 (as WHITESNAKE)", "ジャニメタル (ジャニーズメタルアレンジ)", "タミリードギュー (as MOTLEY CRUE)",
    "ドラゴンスープレックス (プロレス曲トリビュート)", "ユニット)", "優希野", "暗黒帝國 (オリジナル)", "38.2°C", "DimPles", "Fearthtop", "HerBirds☆",
    "Kuse-Mon²", "NOVA", "Only Your Minds", "cocktail", "sugar drop", "でしゃバン", "石井三姉妹", "食いしん坊同盟",
    "Good Night KAZUKI", "KEN-TEET", "SUGAR CIGARETTES", "THE SANDAI HEARTS", "かずきPow", "しゅうほのでりへる記",
    "だエでとうおめ〜", "イケメン2人デブ2人", "インキンファックぽこちん", "マシンガンエチケット", "卍インターネット老人会卍", "BARI BUMP OF CHICKEN",
    "HNY,and Beginning of Live Show", "THEうおwRALCIGARETTE", "UBER EATS", "しゃんとせぇ牛しぐれ丼",
    "どうせコピーバンドなんで大したことないっすよ", "りょたち。", "イヤンクズスキネー", "ハダカミタイ", "ブィーンライブ", "ミナミニスワルヤ", "元旦わっしょい兄弟", "Gyoi 5",
    "ろぜむじか", "キタ♦️キタ〜ン", "ヘブバンド", "俺だけは好きなコンテンツ", "洋子!!! on あいす", "蒼井エイル",
)
ROUND8_ECLAT_DANCERS = (
    "AKIHO", "ITTA", "FUTABA", "KAKERU", "Kairi", "Kazuki", "Keisuke", "LEGO", "MacKey", "Mitsuki", "harry",
    "RIONA",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND8_BAND_ARTIST + ROUND8_ECLAT_DANCERS})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND8_BAND_ARTIST + ROUND8_ECLAT_DANCERS})
# 2026-12-29 라운드8 — お笑い 9공연 제외 뒤에도 남아 있던 자동 생성 껍데기 프로필 アルバカーキ(お笑いコンビ) → artist.
# (나머지 6개 껍데기 프로필 ストレッチーズ·十九人·兄弟·トワイライト渚 中野·シャワーカーテニスト·ボブのコーラ 는
#  이벤트 제외로 팀 행이 사라져 data/idol_team_profiles.json 에서 제거한다.)
TEAM_TARGET_OVERRIDES[_norm_name("アルバカーキ")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("アルバカーキ")] = "artist"
# 2026-12-29 라운드8 — 랭킹 64팀(팀 행이 없어 모달이 비던 팀)에 팀 행을 만들어 준다(PROFILE_ONLY_TEAM_KEYS).
# 그중 이미 artist 로 정한 2팀은 랭킹 모달 팀 행이 artist+underground 조합이 되지 않게 category 도 artist 로 맞춘다.
TEAM_CATEGORY_OVERRIDES[_norm_name("朝練ガールズ")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("哲誠")] = "artist"
# 2027-01-01 IMG_5611·5612 긴급 수리 — 初音ミク(버추얼 싱어)는 category 만 artist 로 정해져 있고
#  target_type 이 기본값 idol 로 남아, 그 공연 카드가 地下アイドル 탭(data-cat="chika")에 섞였다.
#  비아이돌 아티스트로 target_type 도 artist 로 맞춘다.
TEAM_TARGET_OVERRIDES[_norm_name("初音ミク")] = "artist"

# 2026-12-29 라운드9 스캔 — 빈 idol 850팀 전수 감사에서 비아이돌 확정 212팀 → artist.
#  내역: 밴드·록·V계 76 · 애니송·성우·캐릭터 37 · 연극·무대·리딩드라마 34 · 촬영회(スタジオエコロ 34−정크1, 기타 5) 38 · 클럽·DJ·踊ってみた 27.
#  공연 상세(공식·티켓 페이지) 확인 기준 · 랭킹(data/idol_member_followers.json) 겹침 0(팀·멤버 모두) ·
#  실제 아이돌(EBiDAN TOKYO·ILLIT·HANA·Number_i·Aぇ! group·Hey! Say! JUMP·ACEes·4EVE·BINI·DIALOGUE＋·Lienel·iLOUZ·
# つぶつぶ★DOLL·S 및 high 제외 6명) 0건 확인.
#  정크 2건(ROUND9_NON_IDOL_JUNK: '受付：みおり' '特になし')은 사람·팀 이름이 아니라 artist 로 넣지 않는다 —
#  각각 全東京写真連盟 新春スタジオ水着撮影会(portal-tick-7edb2b13ab)·フェチフェス33(portal-tick-604e6da199) 회장 접수/빈칸 라인업이라
#  이벤트 드롭으로 팀 행이 사라진다.
ROUND9_NON_IDOL_ARTIST = (
    "三森みな", "三田悠貴", "佐野エリカ", "佐野水柚", "南かりん", "司馬わかな", "堀みなみ", "宗像 茜衣（むなかた　あい）", "山田あい", "心心", "春槻 奈々（はるき なな）",
    "月乃りな", "東かなめ", "松島かのん", "林未珠", "桜木美貴", "橋本梨菜", "櫻 あきの（さくら あきの）", "河路由希子", "湊みそら", "潮崎まりん", "白木聖菜", "白石莉子",
    "秋田そな", "稲葉　ちひろ（いなば　ちひろ）", "絹笠　奈桜子（きぬがさ　なおこ）", "美神みな", "葉月あや", "谷碧", "野村　ひとみ（のむら　ひとみ）", "雨宮いおん", "須能咲良",
    "高本真緒", "ばぶみもえ", "ぷっぷちゃん", "冬尻ぼむ", "和泉うれい", "大内真佑花", "中村栄里", "伊地華鈴", "佳倉ななか", "内海里菜", "南名弥", "坂本夏海",
    "夢望めい", "夢望めい(山乃メイ)", "小椋愛理", "岡本麻李", "岸川佳世", "工藤ひなき", "影山貴広", "新木美優", "日渡美伽", "柴田柚巴", "栗原みさ", "桜木まつり",
    "梅岡希", "椿あい子(丸山あいこ)", "橋本羽来", "清水大登", "清水聖(@04maria_s)", "百瀬るう", "石井未来", "福岡芽依", "糟谷舞", "織本真綺", "美澄空",
    "花川怜奈", "里美咲華", "門野翔", "髙宮らん", "鵜飼りんね", "ASH(ASH DA HERO)", "CHiCO", "Dhalsim(ASH DA HERO)", "JELEE",
    "KATSU(angela)", "Straylight", "atsuko(angela)", "sajou no hana", "sana(37/sajou no hana)",
    "アイドルマスターシャイニーカラーズ", "シスター・クレア", "北原沙弥香", "坂野愛羽", "大熊和奏", "天沢朱音", "奥村優季", "学園アイドルマスター", "宮野芹", "小宮有紗",
    "小戸森穂花", "星宮じゅりあ", "朝陽花菜", "水樹あや", "涼ノ瀬葵音", "温泉むすめ", "湯浅かなえ", "瀬古梨愛", "田所あずさ", "石井あみ(歌手)", "綾咲穂音", "花宮初奈",
    "薮島朱音", "藤野こころ", "角田信朗", "鈴原希実", "鈴木みのり", "青山なぎさ", "9W3R7Y", "DJ 眠眠", "FAIO", "HEAVEN’S GATE CREW",
    "Hatoto", "MR", "NOIA", "Q -Rabbit", "higma", "icesawder", "usabeni", "いぶてそ", "かもだしょ", "きょりっくあ", "きりん",
    "しぐりあ/Sigria", "なぎヒナ", "はっぱ/Leaf", "ほり", "もゆる", "凛空", "前髪ぱっつん少年", "松林てろる", "神と和解せよ", "負傷クレア", "重音テト",
    "長谷川迷子", "-ACT- Sleepless Endorphine", "ADLER゜", "Are Square", "Ba 那オキ）", "COPES", "COPY CRUSADERS",
    "CRACKS", "Cats Rule The World", "DD5", "DENTAKU", "DUBLE DOOR", "DaNNY", "Dacco", "DiVFlax",
    "Die!! Oh!! Joe!!", "Drum：Shinya", "EVE OF THE LAIN", "Free Aqua Butterfly", "Have a good age",
    "In Droves", "Inner rice field (オリジナル)", "Junkie Machine", "Kegoi", "MARY.!!!", "Maxx Xero",
    "NKG (as ASIAN KUNG-FUGENERATION )", "No Mad", "ODMR", "Orangey", "QUENN RABBIT", "Rakshasa", "SKA FACE",
    "SPIKE", "Shige-Bitch", "Support Member Guitar：JOHN", "TANGERINE", "THE JAPANESE PRIDE",
    "THE RABBIT'S FOOT", "THE・五右衛門", "TЯicKY", "UNDEREDGE", "UNFACTION", "Wienners /打⾸獄⾨同好会",
    "botolph dissidents", "byakko", "craft unit/trailer: prunus dulcis", "flyer: miwa suzuki",
    "food: harry’s sandwich co. pop-up", "gaizao", "materia.", "shallm", "snow flakes", "tAiki (STOVE ROOM)",
    "the FꓤAIL", "vj: Namidia", "あけぼし☆りさいくる (LiSA)", "あをいはる", "けいさく&べーやん(SUBLIMINALS)", "すぴか＠弾き語り", "ちびらり",
    "のろゐみこ", "アノコロイド", "アルル", "ノイロウゼ", "ノーサイド・アウトサウダー", "ハイダンシークドロシー", "ヒルマ弘バンド", "ピノキヲ", "人格ラヂオ （Vo,Gu 悠希",
    "大祀(天照、Neu:NOIZ)", "定時後ビアタイム (90年代アニソン)", "小川屋", "小川徹（piano）", "最強", "東京、君がいない街", "石井真之",
)
ROUND9_NON_IDOL_JUNK = ("受付：みおり", "特になし")
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND9_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND9_NON_IDOL_ARTIST})

# 2026-12-29 라운드10 스캔 — 빈 idol 628팀 전수 감사에서 비아이돌 확정 140팀(52클러스터) → artist.
#  내역: 밴드·록 60 · 댄스 쇼케이스 22 · 어쿠스틱 12 · 크리에이터(게임 스트리머) 9 · 밴드/DJ 7 · 애니송·성우 7 ·
#  싱어송라이터 8 · 토크 8 · 아카펠라 3 · 탤런트 2 · 오케스트라 1 · 보컬 유닛 1.
#  공연 상세(공식 회장 스케줄·TicketDive·TIGET·공식 사이트·공식 X) 확인 기준 · 랭킹(data/idol_member_followers.json)
#  팀·멤버 겹침 0(동명 충돌 8명은 전원 high 제외 — AI·HINA·hono·Rina·Ayaka·あむ·めい·ゆら·蓼丸いちれん) ·
#  실제 아이돌(EBiDAN TOKYO·ILLIT·HANA·Number_i·Aぇ! group·Hey! Say! JUMP·ACEes·4EVE·BINI·DIALOGUE＋·Lienel·
#  iLOUZ·つぶつぶ★DOLL·MAX) 0건 확인. 잡종 라이브하우스가 많아 회장 가드 대신 팀 단위 artist 오버라이드만 적용한다.
ROUND10_NON_IDOL_ARTIST = (
    "777Lee", "Aiha", "Ami（Momo number他）", "Coney", "IRoHA(AGELESS他）", "KINARI", "Ka_chan", "MIZUKI", "Mio", "NAJU", "Ricky", "ShiNJu",
    "ami（FEALESS他）", "cohane", "harama", "iroha(ami×MIO×iroha他）", "saaya", "shi-h⭐︎", "レナ", "咲綺", "市川珠葵", "泉里晏", "RURI", "うさたん", "じんとに【ジントニックの隠れ家】",
    "ぴょん", "ゆきドラ", "りなてぃ（天音利梛）", "サイちゃんネル", "サワコ", "砂利ボーイ", "HIPLIN & Unruly BE", "Kamachu(DENIMS)", "MASIB", "MOTTY(Zeela)", "N4TURALKILLERS",
    "ajiheng", "ザストロングパンタロンX", "シュガーズ", "限界突破♡らぶ電波（立命館大学 Clef）", "鳶尾海（関西大学 Brooklyn304）", "ClubGalaxyProject", "Ots_ma_Q", "あこまく（仮）",
    "ずっとマクロスでいいのに。", "娘々飯店大塚店", "銀河クジラ7号", "闇キュルル！", "Stage-Flight", "mosh dive", "MazeWalker", "Beyond of the Garden", "GTK GROOVE LABO",
    "SAMURAI HEAD", "玉野莉音。", "アゴノス", "モノノケノノモ", "あらいやかしこ", "KNOTS BAND", "Gum Girl", "jasui vision", "ロマネスク実験", "HEART RATE QUEEN", "ドナーノンシュガー",
    "夜が明ければ", "HEP BURN", "PHOEBE", "Yokai Village", "シドロ喪ドロ", "地底湖", "Majestic Sky", "Hiyu", "Soier", "YOMOSUGARA (acoustic)", "落成書",
    "Phantom Style", "ender:tic", "令和黎明期", "成田童夢", "遠山大輔(グランジ)", "ichigo(岸田教団&THE明星ロケッツ)", "上杉真央(mAO)", "霧島若歌", "そのた(SONOTA)", "吉田凜音(RINNEEE)",
    "堀越せな", "長谷川玲奈", "大浦康平", "白噛ましゅー", "神谷玲", "竹之下拓哉", "AC!U GROMOV CHIMAIRA", "Tokyoかけひき俱楽部", "オフィスカジュアルズ", "Emanone", "Nothing Neverminds",
    "Qoonelu FOOD: 高山クオリティー", "ORBIT", "岡田治郎", "樋口素之助", "CRAYON YUCHI", "KING RYO", "NAOMICHI", "NEVER FADE", "ミスエルバンド", "ammo", "the奥歯's",
    "telesquall", "くらし FOOD: Handies 高山クオリティー", "ぁみ(ありがとう)", "田中俊行", "マツタケワークス", "怪人二十面奏", "中西豪", "松澤由実(松澤由美)", "山口タイト", "渡辺“kagome”佑輔",
    "DOG inThePWO", "Dragon Pony", "NRQ", "OLEDICKFOGGY", "mekakushe", "おおきあさみ", "カノエラナ【あにまるぐみ】", "ハリケーンミキサー", "パシフィック フィルハーモニア東京",
    "モリナオフミ（フラチナリズム）", "原口誠", "植田健一 原口誠", "Hama(Psalm)", "伊沢ビンコウ", "PANA", "藤田ユウキ(バンビーノ)", "Calls Name Again", "ELISE", "HIKKA", "メイ・シモネス",
    "ASOBI同盟", "ちょまど", "ジョニーヘンドリクス",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND10_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND10_NON_IDOL_ARTIST})
# 2026-12-29 라운드11 스캔 — 빈 idol 1,122팀 전수 감사에서 비아이돌 확정 고신뢰 249팀 → artist(캐릭터 15팀은 character).
#  내역(17클러스터): 第77回NHK紅白歌合戦 50 · 第10回ももいろ歌合戦 50 · ECLAT Vol.2 댄스 쇼케이스 59 · GOLD DISC 2027 35 ·
#   AniRAVE DAY2 15 · MOGRA YEAR END PARTY 2 · COUNTDOWN AKIHABARA 7 · ヘブンバーンズレッド 5th 7 · 劇団TEAM-ODAC 11 ·
#   Core Change!! 4 · 存在声明 2 · 八王子わっしょい 2 · 岸谷香感謝祭 1 · しりあがり寿presents 1 · シネマダミス 2 ·
#   프로하ンバーガー巨匠＆사이버凡人 1(なんちゃらフェス 라인업) → 합 249팀.
#  YEAR END FESTIVAL☆2026-2027「浪漫チック★大暴走!?」 15팀은 이미 artist(추가 전환 0) — 이벤트 자체는 MANUAL_DROP_EVENT_IDS 로 제외.
#  공연 상세(회장·주최 공식 스케줄·TicketDive·TIGET·공식 사이트·공식 X) 확인 기준 · 랭킹(data/idol_member_followers.json)
#  팀·멤버 겹침 0(동명 충돌 hold 63건은 전부 제외 — AI·HINA·Rina·hono·AYAKA·Momo·NANAKA·RIKU·RINO·SHiON 등) ·
#  실제 아이돌 0건(EBiDAN TOKYO·M!LK·DXTEEN·EBiDAN NEXT·ONE LOVE ONE HEART·ピンク・レディー·VIBY·MADAMADA·ROIROM·
#  스타프라넷·Not Found·by standard·MyM·ex-idol 다수는 전부 high 제외) · KEMONO FES·なんちゃらフェス는 진짜 지하아이돌 공연이라 유지.
#  · 실제 캐릭터(애니·마스코트·작품명) 15팀은 target_type=character(category null) — ピカチュウ·ちいかわ·くまモン·ルフィ·
#    パンどろぼう·ポムポムプリン 등 팀 카드가 'キャラクター' 배지만 달게 한다(地下 배지 금지 가드 그대로).
ROUND11_NON_IDOL_ARTIST = (
    "野田クリスタル(マヂカルラブリー)", "荒木さくら", "加賀まりこ", "L'Arc〜en〜Ciel", "小室哲哉", "青木遥", "田中誠人", "Vaundy", "T.M.Revolution",
    "村上宗隆", "三浦璃来", "りくりゅう", "TM NETWORK(TMN)", "若林正恭(オードリー)", "春日俊彰(オードリー)", "モナキ", "鈴木聖美", "さだまさし",
    "新浜レオン", "寺田心", "中島みゆき", "オードリー", "浜辺美波", "松坂桃李", "豊崎愛生", "朝井リョウ", "角野隼斗",
    "鈴木雅之", "未唯mie", "朝井彩加", "髙木美帆", "木原龍一", "瀬戸光", "小林旭", "青木マッチョ", "福山雅治",
    "増田惠子", "玉置浩二", "浅田春奈", "飯塚悟志(東京03)", "伊勢大貴", "エレガント桐生", "オーイシマサヨシ(大石昌良)", "大江裕", "大原櫻子",
    "かが屋", "氣志團", "しなこ", "ジョー・力一", "東京ホテイソン", "土佐兄弟", "Night Tempo", "仲村宗悟", "野々村真",
    "花柳糸之社中", "パンダドラゴン", "ヒダノ修一", "一彩", "松崎しげる", "松本明子", "松本梨香", "三山ひろし", "亜咲花",
    "和泉風花", "関根瞳", "海弓シュリ", "近貞月乃", "髙橋美空", "嶋野花", "上原りさ", "佐藤弘道", "島津亜矢(アヤ・シマヅ)",
    "スパイシーガーリック", "はいだしょうこ", "ハラミちゃん", "微熱DANJI", "横山だいすけ", "小山璃奈(小山リーナ)", "国松真梨華", "臼井萌音", "ちばひなの",
    "中村茉稟", "梶川愛美", "本堂環稀", "福田桃芭", "飯島優花", "杏莉", "Ami（Clown・Momo number）", "Fuma sano", "HONOKA",
    "KAICHI", "MiYu（Momo number他）", "Nayuna", "RION", "Rinku", "Rukia.", "Ryota", "SAM", "SENKA＊千夏",
    "SHOYA", "SHU", "TAIJU", "TAIKI", "TAKETO", "TAKUMI", "TATSUKING", "TKTR", "Taiga",
    "Taishi", "Tatsuya", "Towa", "UJI", "YONA", "YU,", "YUKITO", "You-Ya", "Yukari",
    "ayu", "chihiro", "maimai", "mako", "manami", "mirika", "mocchan", "nagisa", "okamoo",
    "riko", "rikuto", "tela", "to-ko", "wayz", "けんけんは。", "みなも", "ゆうや", "ゆぱみじは",
    "ゆーた", "りょーま", "クラモトマユ", "トミー", "ハル", "ユカリ", "一咲永", "大翔", "百琴",
    "紫苑", "遼", "Alicemetix", "DJ Heero Yuy", "DJ naePi-YO", "GEKIYABA GEKIKAWA GANG", "Hylen / 宇佐美祐二", "K's", "KMNZ",
    "KMNZ LITA", "KMNZ NERO", "KMNZ TINA", "KOTONOHOUSE", "LAKU", "Mone(OKINI☆PARTY’S from 電音部)", "PSYQUI", "Pa's Lam System", "Renka chan",
    "Syoronpo.", "Tyrkouaz", "WATARU", "YUC’e", "hara", "phritz", "quoree", "t+pazolite", "yuigot",
    "あぽろ", "つんこ", "ウ山あまね", "ケンモチヒデフミ", "ハレトキドキ", "ヒラテマリノ", "原口沙輔", "天乃おつげ", "椎乃味醂",
    "玲音", "Suupeas", "はるぽん", "チバニャン", "ヒゲドライバー", "七海うらら", "三波春香", "咲川ひなの", "春日さくら",
    "本村玲奈", "櫻川めぐ", "武田雛歩", "百瀬帆南", "絵森彩", "倉知玲鳳", "D.watt/七条レタス(IOSYS)", "高木美佑", "Aoto(REAL AKIBA JUNIORZ)",
    "Assertive", "Shinnosuke", "VJ SyuN", "ぽにょ皇子", "パルム", "龍(リアルアキバボーイズ)", "前川涼子", "古賀葵", "天海由梨奈",
    "柿沼洋平(ヘブンバーンズレッドプロデューサー)", "楠木ともり", "田口尚平", "いとう大樹", "河合健太郎", "河下楽", "堺萌香", "春斗(CUBERS)", "山田ジェームス武",
    "飯塚理恵", "小西啓太", "中太花梨", "坂場明日香", "瀧澤僚太", "3939GIRLY", "SkaPunCelt", "Skade", "ノーサイド・アウトサイダー",
    "ES-TRUS", "Machinearhythm", "CELCY", "Recca", "Unlock the girls", "Romi-Hari-Club", "春川芽生", "飯田ヒカル", "プロハンバーガー巨匠＆サイバー凡人",
)
ROUND11_CHARACTER = (
    "ピカチュウ", "ちいかわ", "くまモン", "ピーチ姫", "ルフィ", "うさぎ(アニメちいかわ)", "ヨッシー", "キノピオ", "ルイージ",
    "にせパンどろぼう", "パンどろぼう", "ウマ娘 プリティーダービー(gal’up!)", "ポムポムプリン", "前橋ウィッチーズ", "ヘブンバーンズレッド",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND11_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND11_NON_IDOL_ARTIST})
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "character" for n in ROUND11_CHARACTER})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): None for n in ROUND11_CHARACTER})
# 2026-12-30 라운드12 스캔 — 라운드11 medium 66팀 공식 재검증에서 비아이돌 확정 high 28팀(8클러스터) → artist.
#  내역: 무대배우·주최 6(みつきちゃんのお誕生日会) · 성우·밴드 프로젝트 6(リ・クレッシェンド！) · 밴드 5(ESAKA MUSE BAND×IDOL 3 · 武蔵野音楽祭 2) ·
#        싱어송라이터 5(PiAまつり) · 토크 3(ゾマ 2 · テレビの話をするライブ 1) · 동인보컬 3(ぷてぃりぼん＃2).
#  공식 스케줄·주최 TIGET·공식 X/사이트 확인 기준 · 랭킹(data/idol_member_followers.json) 팀·멤버 겹침 0 ·
#  실제 아이돌·ex-idol·동명 충돌(hold 56·medium 18)은 전부 제외. artist+underground 금지 가드 준수(category 도 artist).
ROUND12_NON_IDOL_ARTIST = (
    "おめがリオ", "ゾマやかじゃない！(リアルアキバボーイズ)", "タカフジチヒロ", "山腰美月", "戌岡あやめ", "星乃彩月", "溝渕智都", "鈴木南", "あいの", "むむ猫", "セラフィー", "Fuki(Fuki Commune,天外冬黄)",
    "成美(ex-DESTROSE)", "三村遙佳", "槇すいれん", "星野沙織", "蓮水杏那", "NEAD", "Romansquall", "ロマンス失敗学", "CORAL", "David Wei", "Gigi", "momoca", "みさーもん", "奇奇愛愛",
    "宇宙団", "木月洋介",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND12_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND12_NON_IDOL_ARTIST})
# 2026-12-30 라운드13 스캔 — 라운드12 잔여 비아이돌 재검증에서 비아이돌 확정 high 18팀(4클러스터) → artist.
#  내역: 록·비주얼계·스윙록 밴드 13(TuneCore 아티스트 페이지·공식 사이트: SUPERKNOVA · MUJINA · Me'lock Stock · DAMNED · グラビティ · せだい · pup ·
#        ガーベラマフラー · 海風邪 · THIS VERY DAY · PHONICLINE · Requiem HARU. · Azavana) · 싱어송라이터·유닛 3(音虎とErii · あくあ ゆい · 心愛 -KOKONA-) ·
#        DJ/트랙메이커 1(KAYLLY) · 록뮤지션 1(大槻ケンヂ(筋肉少女帯).
#  공식 TuneCore 아티스트 페이지·공식 사이트·공식 X 확인 기준 · 랭킹(data/idol_member_followers.json) 팀·멤버 겹침 0 ·
#  실제 아이돌·ex-idol·동명 충돌(hold 56 · medium 24)은 전부 제외. artist+underground 금지 가드 준수(category 도 artist).
#  · Azavana: idolgenba 자동문구는 'アイドルグループ'지만 공식 사이트(azavana-official.com)가 ヴィジュアル系 5인 밴드(Vo.遼/Gt.諒平/Gt.詩結/Ba.Яyu/Dr.S1TK) → 밴드 확정.
#  · MUJINA: 8인조 스윙록 밴드(트럼펫·색소폰·트롬본·우드베이스·키보드·기타·드럼·보컬 · Shibuya eggman 인터뷰) → 밴드 확정.
ROUND13_NON_IDOL_ARTIST = (
    "SUPERKNOVA", "MUJINA", "Me'lock Stock", "DAMNED", "グラビティ", "せだい", "pup", "ガーベラマフラー", "海風邪", "THIS VERY DAY", "PHONICLINE", "Requiem HARU.",
    "Azavana", "音虎とErii", "あくあ ゆい", "心愛 -KOKONA-", "KAYLLY", "大槻ケンヂ(筋肉少女帯",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND13_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND13_NON_IDOL_ARTIST})
# 2026-12-30 라운드14 스캔 — 11:00 자동 싱크(8f2f105)로 포털 라인업에서 새로 들어온 신규 118팀 중 비아이돌 확정 high 53팀(7클러스터) → artist.
#  내역: 音泉祭り2027東京 성우 개인 22 · 舞台『ロックは淑女の嗜みでして』 무대배우 8 · 『ちゅうえい王国24』 개그맨 6 ·
#        第５９回年忘れにっぽんの歌 TV 진행자 3 · 高柳知葉のともちゃんち vol.2 성우 2 · 俊龍K(カ・ラ・オ・ケ) 음악 관계자 6 ·
#        공식 사이트·X·TuneCore 확인 음악 아티스트·밴드 6(SuiseiNoboAz · XLAMP · ドリルパープル · Adult family · 鈴木愛理 · daisansei).
#  공식 사이트·이벤트 페이지·Eventernote·LivePocket·TIGET 200 확인 기준 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  실제 아이돌 오분류 0 · medium 5 · hold 1(川本紗矢) 은 제외(억지 분류 금지). artist+underground 금지 가드 준수(category 도 artist).
#  · 鈴木愛理(元℃-ute · 현 솔로 아티스트)만 근거상 경계선이나 아티스트 명의 공식 사이트(airisuzuki-officialweb.com 200) → artist 확정.
#  · 大森靖子 는 랭킹 ZOCX 멤버명과 겹쳐 비아이돌이 아닌 별칭→ZOCX 로 처리(이 목록에 없다).
ROUND14_NON_IDOL_ARTIST = (
    "七瀬つむぎ", "下野紘", "中村カンナ", "佐伯伊織(NU-KO)", "佳原萌枝", "土岐隼一", "大渕野々花", "岸本卓也", "峯田大夢", "早乙女じょうじ", "松井恵理子", "松岡禎丞", "松田彩音", "波多野翔", "涼本あきほ", "照井悠希",
    "種田梨沙", "篠原侑", "結川あさき", "鈴木愛奈", "長月あおい", "高野麻里佳", "青野紗穂", "夏芽", "奈月セナ", "高本彩花", "星波", "高島江梨奈", "佐藤有紗", "楠田亜衣奈", "ちゅうえい（流れ星☆）",
    "片山智勝（スパイシーガーリック）", "井福一本道（ミスター大冒険。）", "りょうせい（ミスター大冒険。）", "なめ", "別府ともひこ（エイトブリッジ）", "中山秀征", "徳光和夫", "飯島直子", "高柳知葉", "髙橋ミナミ", "俊龍", "宗政ノブヒロ",
    "社本悠", "園山ひかり", "太田彩華", "湯浅順司", "SuiseiNoboAz", "XLAMP", "ドリルパープル", "Adult family", "鈴木愛理", "daisansei",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND14_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND14_NON_IDOL_ARTIST})
# 2026-12-30 라운드14 스캔 — artist 행 중복 1: 午前0時のWARUAGAKI (木嶋仁美) 는 기존 artist 행 木嶋仁美/午前0時のWARUAGAKI 와
#  같은 록 프로젝트(공식 X @Hitomi_Kijima 'Vo. 木嶋仁美によるロックプロジェクト'). 아이돌 행으로 남지 않도록 target_type·category artist 로 정리.
ROUND14_ARTIST_DUP_ALIAS = ("午前0時のWARUAGAKI (木嶋仁美)",)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND14_ARTIST_DUP_ALIAS})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND14_ARTIST_DUP_ALIAS})
# 2026-12-30 QA 정리 — 아이돌 아님(공식 확인) → artist.
#  · Buzzer01&.: 공식 X @Buzzer01_offi '♕JAPANESE GIRLS ROCK BAND♕' · TuneCore · 4인조 걸즈 록밴드(Vo.HiMAWARi · Gt.HANNAH · VoBa.真琴 · Dr.みけたま) → artist.
#  · 森崎舞華: 공식 X @MaikaMorisk 'シンガーソングライター' · eventernote 관련링크 → 싱어송라이터(솔로 아티스트) → artist.
#  · DJタマキ: DJ(eventernote ヲタカル大新年会 출연) — 아카네 전수 QA 확정 DJ 7팀과 같은 기준으로 artist.
TEAM_TARGET_OVERRIDES[_norm_name("Buzzer01&.")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("Buzzer01&.")] = "artist"
TEAM_TARGET_OVERRIDES[_norm_name("森崎舞華")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("森崎舞華")] = "artist"
TEAM_TARGET_OVERRIDES[_norm_name("DJタマキ")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("DJタマキ")] = "artist"
# 2026-12-30 라운드15 스캔 — 빈 idol 495팀 전수 재검수에서 비아이돌 확정 high 16팀(5클러스터) → artist 14 · character 2.
#  내역: ① 공식 사이트·프로필 확인 솔로 아티스트 8 — MindaRyn(애니송 가수) · 渋谷すばる · ピコ · KING · 松下 · 志村真白 ·
#        津村友華(NatulaL pLace) · MERRY BAD END(メリーバッドエンド)(공식 표기 ふたりはメリーバッドエンド) ② 밴드·고딕메탈 4 —
#        SEVENTEEN AGAiN · ひろろバンド · Risky Melody · 終音☆眠 ③ 개그맨 1 — ミスター大冒険。 ④ 무대배우 1 — 有栖かほ
#        ⑤ 캐릭터 2 — μ’s(『ラブライブ!』 가공 아이돌 그룹) · ちぃたん☆(카와우소 요정 캐릭터).
#  공식 사이트·X·TicketDive·Eventernote 200 확인 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  medium 5 · hold 12 는 미반영(억지 분류 금지). artist+underground 금지 가드 준수(category 도 artist) · character 는 category null.
ROUND15_NON_IDOL_ARTIST = (
    "MindaRyn", "渋谷すばる", "ピコ", "KING", "松下", "志村真白", "津村友華(NatulaL pLace)", "MERRY BAD END(メリーバッドエンド)", "SEVENTEEN AGAiN",
    "ひろろバンド", "Risky Melody", "終音☆眠", "ミスター大冒険。", "有栖かほ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND15_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND15_NON_IDOL_ARTIST})
#  · MERRY BAD END(メリーバッドエンド) 는 第10回ももいろ歌合戦 공식 명단 표기 'ふたりはメリーバッドエンド' 로 이름을 정리한다
#    (아래 TEAM_NAME_NOTE_FIXES · 라운드15). 표기 정리 뒤 팀 키는 공식 명칭이 되므로 override 도 공식 명칭에 건다.
TEAM_TARGET_OVERRIDES[_norm_name("ふたりはメリーバッドエンド")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("ふたりはメリーバッドエンド")] = "artist"
ROUND15_CHARACTER = ("μ’s", "ちぃたん☆")
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "character" for n in ROUND15_CHARACTER})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): None for n in ROUND15_CHARACTER})
# 2026-12-30 라운드16 스캔 — 빈 idol 483팀 전수 재검수에서 비아이돌 확정 high 7팀(3클러스터 · 전원 밴드) → artist.
#  내역: ① Aporath 1st Album「NOTICE」Release TOUR FINAL EPISODE(2027-02-05 アメリカ村DROP) 라인업 밴드 5 —
#        Aporath(愛媛 Cinematic Alternative Metal Band) · LAST SCREAM DAYZ(2015년 결성 4-piece post-hardcore/metal scream) ·
#        SUBLIMINALS(大阪 메탈코어 6인조 2020년 결성) · THE MAYTH(香川 メロディックハードコア 2012년 결성) · WONT(三重県発 ラウドバンド Since 2024)
#        ② ixSCREAM CORPSE — 大阪 보컬리스트 REMI의 프로젝트 밴드(beyond-osaka 2027-07-24 · tiget performers 171824)
#        ③ スランプガール — 東京中野区鷺宮발 4인조 밴드(Eggs · O-Crest 2026 Year End Party 라인업).
#  공식 사이트·TuneCore·Eggs·오리콘 등 200 확인 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −7 · artist+underground 금지 가드 준수(category 도 artist).
ROUND16_NON_IDOL_ARTIST = (
    "Aporath", "LAST SCREAM DAYZ", "SUBLIMINALS", "THE MAYTH", "WONT", "ixSCREAM CORPSE", "スランプガール",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND16_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND16_NON_IDOL_ARTIST})
# 2026-12-30 라운드17 스캔 — 비아이돌 high 8팀 → artist(전원 blank · 분모만 −8).
#  ① Star Lounge(渋谷) 2027-01-13·14「anniversary of meeting」 공식 스케줄 링크 라인업(밴드·싱어송라이터·힙합):
#     ELBRUNCH(힙합 아티스트 · elbrunch.jp) · マエノミドリ(男女二人組アーティスト · bitfan PROFILE) · ILL-800(래퍼 · TuneCore Japan) ·
#     HOMEY(ラッパー·싱어송라이터 · homey-web.com) · RHYME CHOP(힙합 아티스트 · Spotify·Eggs) ·
#     白羽-Kiyoha-(소리아티스트 ex.Dippin'SHE · nextstar-journal) · Levii(Self-produced Singer-Songwriter · lit.link/levii).
#  ② 銀ゲンタ — 배우·연출가(Ruby Parade 공식 프로필 · TOKYO流星群 가입 발표 · gentashirogane.com).
#  공식 사이트·X oembed 등 200 확인 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −8 · artist+underground 금지 가드 준수(category 도 artist).
ROUND17_NON_IDOL_ARTIST = (
    "ELBRUNCH", "マエノミドリ", "ILL-800", "HOMEY", "銀ゲンタ", "RHYME CHOP", "白羽-Kiyoha-", "Levii",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND17_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND17_NON_IDOL_ARTIST})
# 2026-12-30 라운드18 스캔 — 비아이돌 high 2팀 → artist(전원 blank · 분모만 −2).
#  · TNP — ALICE NINE의 Tora·Nao 유닛 TNP (Tora and Nao Project) · 록 프로젝트(mizinkofact.com/tnp-top/ · alice9lives.com).
#  · 吉田尚記 — 프리 아나운서·라디오 퍼스낼리티(元ニッポン放送) · 「アイドル歌会」 진행·기사·단카 선자(yoshidahisanori.com · ja.wikipedia).
ROUND18_NON_IDOL_ARTIST = (
    "TNP", "吉田尚記",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND18_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND18_NON_IDOL_ARTIST})
# 2026-12-30 라운드18 — 스캔 스냅샷(e1e7fea0) 뒤 자동싱크(cbacea7b)가 라이브하우스 라인업에서 새로 들인 blank idol 13팀 중
#  비아이돌(밴드·싱어송라이터·보카로P·歌い手) 13팀 → artist(분모만 −13).
#  · 2027-02-06 新宿Zirco Tokyo「Days,near LAND Presents バンド×歌い手×ボカロP Together Vol.3」 라인업 6팀:
#    流田Project(仮面4人組ロックバンド · nagaredap.jp) · Nuz(밴드 · 1st Mini Album Release Tour) ·
#    Parallel Frank(大阪)(大阪エレクトロポップROCKバンド · parallelfrank.com) · 惡抱味(わるだくみ · ソロ・アーティスト · TuneCore/bitfan) ·
#    アイリスアウト(新潟)(新潟発アニメーションロックバンド · irisout.ryzm.jp) · mira&影わさび(歌い手 유닛 · TicketDive artist).
#  · 2027-02-25 渋谷Star Lounge「黒木隆弘presents パワスポ vol.4」 라인업 7팀:
#    黒木隆弘(シンガーソングライター · kurokitakahiro.bitfan.id · パワスポ 원맨 시리즈) · 啓太(愛媛出身男性シンガー · keita-official.com) ·
#    レミド(ソロシンガー · 吉祥寺SHUFFLE 원맨) · 優矢(男性シンガー · navey floor AKASAKA) ·
#    10ripeeee(大阪拠点の応援ソングライター · 10ripeee.aremond.com) · VoLCANO(良太·翔太郎 2인조 남성 보컬 유닛 · fosmusic.com/volcano) ·
#    清水貴光(関東のシンガーソングライター · lit.link/TAKAMITSU_SHIMIZU).
#  공식 사이트·TuneCore·Eggs·TicketDive·X oembed 200 확인 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −13 · artist+underground 금지 가드 준수(category 도 artist).
ROUND18_AUTOSYNC_NON_IDOL_ARTIST = (
    "流田Project", "Nuz", "Parallel Frank(大阪)", "惡抱味", "アイリスアウト(新潟)", "mira&影わさび", "黒木隆弘", "啓太", "レミド", "優矢", "10ripeeee",
    "VoLCANO", "清水貴光",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND18_AUTOSYNC_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND18_AUTOSYNC_NON_IDOL_ARTIST})
# 2026-12-30 라운드19 스캔 — 비아이돌 high 5팀 → artist(전원 blank · 분모만 −5).
#  · 吉田裕 — 吉本新喜劇の座長(お笑い・新喜劇俳優). 『LIVE SDD BICYCLE 2027』(大阪城ホール) 「SDD吉本新喜劇」파트 · shinkigeki.yoshimoto.co.jp · fmosaka.net/sdd/bicycle/live_2027 · PR Times 2026-12-25.
#  · 谷口慶介 (Playwright) — ディスクユニオン制作部・Playwright 레이블 디렉터(음악 프로듀서·DJ). playwright.jp/about(DIRECTOR) · ja.wikipedia Playwright · 渋谷Star Lounge 2027-02-05 스케줄.
#  · 高崎"ヘラクライスト"竜爾 — 歌手・俳優(元ユニット GRANDTEMPTATION Vo · バンド「こより」). ameblo.jp/heraryuji · ameba 프로필 · koyori 공식.
#  · omeme tenten — 일본의 록 밴드(2022-04 東京 결성 · 灯 Vo.Gt + Yuji Gt). ja.wikipedia Omeme tenten · eventernote 500556.
#  · へなぎ — 株式会社トイプラ 代表取締役・アイドルプロデューサー. ja.wikipedia へなぎ · X @hngjapan(oembed 200) · トイプラカウントダウン2026-2027 라인업.
#  공식 사이트·위키·보도자료 확인 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −5 · artist+underground 금지 가드 준수(category 도 artist).
ROUND19_NON_IDOL_ARTIST = (
    "吉田裕", "谷口慶介 (Playwright)", "高崎\"ヘラクライスト\"竜爾", "omeme tenten", "へなぎ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND19_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND19_NON_IDOL_ARTIST})
# 2026-12-30 라운드20 스캔 — 비아이돌 high 5팀 → artist(전원 blank · 분모만 −5).
#  · Turtle Frog — 록 밴드(タートルフロッグ). 공식 X @Turtle_Frogg(oembed 200) · Instagram @turtle_frog.band · Eggs eggs.mu/artist/turtle_frog. 『まなみんpresents.【みん祭-MIN FES-】』(2027-01-19 渋谷club vijon).
#  · 山田太郎（Pororoca）— 록 밴드 Pororoca 드럼. 공식 사이트 pororoca.ryzm.jp/biography: 北原魁人(Vo/Gt)·井上広大(Gt/Cho)·山田太郎(Dr) · Skream! 인터뷰. 『音喜利』(2027-01-07 Music Bar LIVEHOLIC).
#  · ティンカーベル初野 — 비주얼계 밴드 色々な十字架 보컬 tink의 솔로 명의(ja.wikipedia 色々な十字架 · 2020년 결성). 『初の私。』(2027-02-21 大塚Hearts Next).
#  · kikato(色々な十字架) — 色々な十字架 기타 kikato(タカユキカトー · ja.wikipedia 멤버 · Mikiki 인터뷰 · X @takayukikato). 『まき誕公開生放送2027～夜の部～』(2027-01-11 阿佐ヶ谷LOFT A).
#  · ささかまリス子(安藤紗々) — 歌手·작사가(元STAR☆ANIS·Mia REGINA · ja.wikipedia 安藤紗々 = 別名 ささかまリス子 · 하트컴퍼니 프로필). 『吉河順央生誕祭 吉河まつり2027』(2027-01-17 秋葉原DearStage).
#  공식 사이트·위키·X oembed 200 확인 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −5 · artist+underground 금지 가드 준수(category 도 artist).
ROUND20_NON_IDOL_ARTIST = (
    "Turtle Frog", "山田太郎（Pororoca）", "ティンカーベル初野", "kikato(色々な十字架)", "ささかまリス子(安藤紗々)",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND20_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND20_NON_IDOL_ARTIST})
# 2026-12-30 라운드21 스캔 — 비아이돌 high 49팀 → artist(신규 blank 68 중 44 + 잔여 blank 293 중 5 · 전원 blank · 분모만 −49).
#  ① 舞台『死にたがりの完全犯罪と部屋に降る七時前の雨』캐스트 12 (有楽町朝日ホール 2027-02-16~20 · TOブックス 공식 캐스트 표 tobooks.jp/shinitagari-stage/cast.html · PR TIMES):
#     中島一博(モリウエさん) · 古幡亮(神崎春人A · WATWING) · 富田麻帆(小3ママさん) · 山川ありそ(楢原さん) · 廣瀬智紀(桂月也) · 福圓美里(ユカリさん) ·
#     蒼生みなみ(水城環A) · 鈴木祐大(日下陽介) · 関谷真由(ボーカル少女さん) · 鮎川太陽(鷹野直純) · 一瀬晴来(水城環B) · 田口司(神崎春人B).
#  ② Project JUVENILE vol.17 『咎狗の詩』캐스트 14 (新生館スタジオ 2027-02-24~28 · eventernote 505605 · X @ActJuvenile):
#     三枝聖 · 井川直紀 · 佐藤梨菜 · 八城怜之祐 · 加藤さや花 · 土山哲朗 · 新井舞衣 · 片山健 · 窪田裕仁郎 · 竹田直央 · 船津祐太 · 荒井日昇 · 藤澤知香 · 藤白結子.
#  ③ フェアリーテイルシアター リーディングライブ #25 チーム紫電(朗読劇) 6 (2027-01-30 · ticketdive.com/event/violet_explosion):
#     伊地華鈴(幸橋鈴和) · 斉藤まなか · 新田柚花 · 河上英里子 · 花沢詩織 · 野村友也.
#  ④ 아스테르오피스 배우 1: 逢咲日彩(18세 · X @Hiiro_Aisaki · アステール☆パーティー2027 2027-02-13 Route Theater).
#  ⑤ お笑いコンビ 2: ガクテンソク · ザ・パンチ(吉本興業 · ロフトプラスワン 공개수록 2027-01-13, livepocket intrb).
#  ⑥ 歌い手 4인 유닛 1: そらまふうらさか(そらる·まふまふ·うらたぬき·あほの坂田。 · 2027-01-02/03 LaLa arena TOKYO-BAY).
#  ⑦ 싱어·밴드 8: 吉田拓郎(第77回NHK紅白) · 上原ひろみ(재즈 피아니스트 · Blue Note Tokyo 2027-01-01) · C-GATE · MIRRORS · View From The Soyuz(新宿ANTIKNOCK 日本男児 vol.68) ·
#     おしりふりふりバンド(ててぱ · bangboo.jp) · 陽音アリア(Singer/작사작곡 · Hal Alia) · 藤本あかり(시즈오카 출신 SSW · UNIVERSAL MUSIC).
#  ⑧ 잔여 blank 293 중 비아이돌 5: 蝋燭 · 轍(하드록·메탈 밴드 · 新宿ANTIKNOCK·池袋BlackHole) · 月宮うさぎ(ULTRA-PRISM 보컬) · 長澤明日香(싱어송라이터) · 山末あつみ(인터뷰어).
#  공식 사이트·위키·티켓 페이지 확인 · 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −49 · artist+underground 금지 가드 준수(category 도 artist).
ROUND21_NON_IDOL_ARTIST = (
    "中島一博", "古幡亮", "富田麻帆", "山川ありそ", "廣瀬智紀", "福圓美里", "蒼生みなみ", "鈴木祐大", "関谷真由", "鮎川太陽", "一瀬晴来", "田口司", "三枝聖", "井川直紀", "佐藤梨菜",
    "八城怜之祐", "加藤さや花", "土山哲朗", "新井舞衣", "片山健", "窪田裕仁郎", "竹田直央", "船津祐太", "荒井日昇", "藤澤知香", "藤白結子", "伊地華鈴(幸橋鈴和)", "斉藤まなか", "新田柚花",
    "河上英里子", "花沢詩織", "野村友也", "逢咲日彩", "ガクテンソク", "ザ・パンチ", "そらまふうらさか", "吉田拓郎", "上原ひろみ", "C-GATE", "MIRRORS", "View From The Soyuz",
    "おしりふりふりバンド", "陽音アリア", "藤本あかり", "蝋燭", "轍", "月宮うさぎ", "長澤明日香", "山末あつみ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND21_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND21_NON_IDOL_ARTIST})
# 2026-12-31 라운드22 스캔 — 비아이돌 high 21팀 → artist(전원 blank · 분모만 −21).
#  ① ECLAT Vol.2 댄스 쇼케이스 12 (世界館 2027-02-06 · ticketdive.com/event/eclat2): TicketDive 공식 상세문 「このステージに立つのは、それぞれが“主役”として輝くダンサーたち。」— 댄서 쇼케이스(아이돌 라이브 아님).
#     Momo · NANAKA · RIKU · RINO · SHiON · Yu-ka · ami(ami×MIO×iroha・FEARLESS） · hono · miyu（hono.miyu number） · yuna · ももこ · はるか.
#     ※ hono·はるか·Yu-ka·ももこ·RIKU·RINO·SHiON·NANAKA·Momo 는 프로필 members 에 같은 이름이 있으나 출처 이벤트가 댄스 쇼케이스 1건뿐 → 팀 행을 artist 로.
#  ② LIQUIDTIME CRUISING 8 (アメリカ村 BEYOND 2027-01-15 · ticketdive.com/event/LIQUIDTIME_CRUISING · beyond-osaka.jp/schedule/detail/58618):
#     TicketDive 상세 「[ACT] K-106 / ajiheng / 宇宙森 / ホシミッツ / ハヤシライフ / Shom  [DJ] Kimists(THE GAME SHOP/P.C.E) / MASARCHY / MASSCO / Mikity(PISTOL) / Rickey-style」 — 클럽/뮤직 이벤트.
#     K-106 · 宇宙森 · ホシミッツ · ハヤシライフ(ACT) · MASARCHY · MASSCO · Mikity(PISTOL) · Rickey-style(DJ).
#  ③ CHOP STICK 1 — 『ガラストロメ!!2』(TOKYOSQUARE in Itabashi 2027-01-09 · garafes.com/events/events-3867) 공식 페이지 「【司会】 CHOP STICK」 = 행사 MC(お笑い · 공식 블로그 「エキサイティング日記」).
#  공식 상세·티켓 페이지 확인 · 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 ·
#  전원 blank(미커버) → artist 전환 시 분모만 −21 · artist+underground 금지 가드 준수(category 도 artist).
ROUND22_NON_IDOL_ARTIST = (
    "Momo", "NANAKA", "RIKU", "RINO", "SHiON", "Yu-ka", "ami(ami×MIO×iroha・FEARLESS）", "hono", "miyu（hono.miyu number）", "yuna",
    "ももこ", "はるか", "K-106", "宇宙森", "ホシミッツ", "ハヤシライフ", "MASARCHY", "MASSCO", "Mikity(PISTOL)", "Rickey-style", "CHOP STICK",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND22_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND22_NON_IDOL_ARTIST})
# 2026-12-31 라운드23 스캔 — 비아이돌 high 11팀 → artist(전원 blank · 분모만 −11).
#  ① 『音喜利』(下北沢 Music Bar LIVEHOLIC 4F, 2027-01-07, TIGET 550719) — 공식 설명 「バンドマン・アイドルによる新春大喜利ライブ … 音楽ではなく「笑い」で対バン」:
#     ティグ（ex.サヨナラの最終回／アビルシティ）(IDOLプロデューサー·作編曲家 · X @TIG_mfmf) · なつき（borderline case）(록밴드 기타 · borderlinecase.jp) · 高円寺のHIRO（a.k.a. ぱるてのんず）(록밴드 ぱるてのんず · parthenons.website).
#  ② 『バトルホビー女子部 Vol.4』(LIVE SPACE racine du noix 2027-01-30, TIGET 550228 「対戦型玩具でアイドルや声優がガチバトル」) — バンドマン·코스프레 퍼포머·성우:
#     うさみけP(ボカロP·2인조 코스프레 퍼포머 · X @usmkP) · せんす(声優 · REBOOT 준소속 · reboottokyo.com) · ゆぼくん(DJ Leeway)((株)トイプラ取締役·아이돌 프로듀서 · X @yubokun) · アオキサトシ(세션 기타리스트 · SUZUNE 공식 suzune.bm-r.jp SPECIAL SUPPORT Guitar).
#  ③ 第10回 ももいろ歌合戦 출연(有明アリーナ 2026-12-31) — お笑い 음악 유닛·가수·여배우:
#     MyM(お笑い芸인 음악 유닛 · STARBASE 공식 starbase.jp/artists/mym/ · 森三中/大島美幸·ガンバレルーヤ/よしこ·まひる) · 南野陽子(歌手·女優 1985 데뷔 · ja.wikipedia) ·
#     inari · Overflow(록 밴드 2팀 — 『KTN pre.『YOHAKUTO』』新宿MARZ 2027-01-18 marz.jp/events/48585 「ARTIST セプテンバーミー, inari, Overflow, すごいバンド名にしたかった。」).
#  공식 상세·티켓 페이지 확인 · 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 없음(테스트 확인) ·
#  전원 blank(미커버) → artist 전환 시 분모만 −11 · artist+underground 금지 가드 준수(category 도 artist).
ROUND23_NON_IDOL_ARTIST = (
    "ティグ（ex.サヨナラの最終回／アビルシティ）", "なつき（borderline case）", "高円寺のHIRO（a.k.a. ぱるてのんず）", "うさみけP", "せんす", "ゆぼくん(DJ Leeway)", "アオキサトシ",
    "MyM", "南野陽子", "inari", "Overflow",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND23_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND23_NON_IDOL_ARTIST})
# 2026-12-31 라운드24 스캔 — 비아이돌 high 63팀 → artist(전원 blank · 분모만 −63 · 라운드23 medium 재검증 3 포함).
#  ① Hype Like it! (幕張メッセ 2027-01-23/24 · 공식 xhl-music.com/feature/hypelikeit · BARKS 2026-11-06 · TicketDive hypelikeit) — 록 페스 HOPE STAGE 아티스트 10(전원 밴드/뮤지션):
#     フレデリック · DURDN · Laura day romance · TENSAIBAND BEYOND · TENDOUJI · SPARK!!SOUND!!SHOW!! · Wienners · DENIMS · 古舘佑太郎(BAND SET) · LITE.
#  ② NORI & UCHINO 生誕祭 (新大久保EARTHDOM 2027-01-09 · 공식 earthdom05.webnode.jp · TIGET 537321) — 하드코어/록 라이브하우스 기획 10(전원 밴드·뮤지션·DJ·폴댄스 퍼포먼스):
#     TOKYO YANKEES · 東京弥無危異寿(TOKYO YANKEES 별표기 · ja.wikipedia) · WORMS'MEAT · CatsWylde · 新宿心音会板谷祐(板谷祐 TUSK ITAYA) · SLEEPERS · CODE NUMBER 69 · BRICK AND BURNER · サキュバスウインク(ポールダンス) · DJ DECATin a.k.a コバン(from 亜無亜危異).
#  ③ shibuya gee-ge. 12/31 「今年一年お世話になりました」(TIGET 539288 · 공식 gee-ge.net) — 싱어송라이터 21(전원 공식 사이트/프로필·ja.wikipedia 확인):
#     亜ノあこ · みつば · 梨奈 · 野崎藍 · tami · RIKA · 杏珠 · 結芽乃 · 朱里乃 · 橋村姫 · mibuki · 深水彩穂 · 純麗 · 野坂ひかり · 犬塚ヒカリ · sanoha · 綴摛なな · 鈴木友里絵 · KANA · 相澤香純。 · 谷利沙紀.
#  ④ 梅田BANGBOO「開運!50ARTIST 1TUNE」(2027-01-06 · 공식 bangboo.jp ACT 리스트) — 싱어/뮤지션 5: 294(つくし) · 星愛 · 文章乞食 · きらりすず · あいみん。(In fifty).
#  ⑤ 기타 단건 14: 夏代めぐみ · 音瀬のあ(성우 크로코다일) · 小玉ひかり(SSW) · 山口澄晴(2018-01-22생 자역 배우) · 黒岩紘翔(2016-03-12생 자역 배우 — 테아토르아카데미 · 무대 캐스트) ·
#     長谷部たまき(배우) · あおぽん(성우) · 石原祐太(SSW·드러머) · 進撃のあわけ(비주얼계 밴드) · Alpha999(록 밴드) · LUNAR(싱어) · K(DJ) · ゆりざべす(싱어) · ろる(아이돌계 SSW).
#  ⑥ 라운드23 medium 재검증 3: PERO(PAPPY LOVE)(뮤직 유닛) · イララモモイ(만화가) · 朝日音葉(배우 WESSAP).
#  공식 상세·티켓 페이지 확인 · 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 없음(테스트 확인) ·
#  전원 blank(미커버) → artist 전환 시 분모만 −63 · artist+underground 금지 가드 준수(category 도 artist).
ROUND24SCAN_NON_IDOL_ARTIST = (
    "フレデリック", "DURDN", "Laura day romance", "TENSAIBAND BEYOND", "TENDOUJI", "SPARK!!SOUND!!SHOW!!", "Wienners", "DENIMS",
    "古舘佑太郎(BAND SET)", "LITE", "TOKYO YANKEES", "東京弥無危異寿", "WORMS'MEAT", "CatsWylde", "新宿心音会板谷祐", "SLEEPERS", "CODE NUMBER 69",
    "BRICK AND BURNER", "サキュバスウインク(ポールダンス)", "DJ DECATin a.k.a コバン(from 亜無亜危異)", "亜ノあこ", "みつば", "梨奈", "野崎藍", "tami", "RIKA",
    "杏珠", "結芽乃", "朱里乃", "橋村姫", "mibuki", "深水彩穂", "純麗", "野坂ひかり", "犬塚ヒカリ", "sanoha", "綴摛なな", "鈴木友里絵", "KANA", "相澤香純。", "谷利沙紀",
    "294(つくし)", "星愛", "文章乞食", "きらりすず", "あいみん。(In fifty)", "夏代めぐみ", "音瀬のあ", "小玉ひかり", "山口澄晴", "黒岩紘翔", "長谷部たまき", "あおぽん", "石原祐太",
    "進撃のあわけ", "Alpha999", "LUNAR", "K", "ゆりざべす", "ろる", "PERO(PAPPY LOVE)", "イララモモイ", "朝日音葉",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND24SCAN_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND24SCAN_NON_IDOL_ARTIST})
# 2026-12-31 라운드25 스캔 — 비아이돌 high 19팀 → artist(전원 blank · 분모만 −19).
#  ① 第10回 ももいろ歌合戦(有明アリーナ 2026-12-31) 엔딩액트·가수·밴드·무용수:
#     レイヤマダ(シンガーソングライター·배우 · 공식 rayyamada.jp · MS Entertainment · TBS「VIVANT」출연) ·
#     Ayumi.(織姫よぞら/オリヒメヨゾラ)(女性歌手 · ja.wikipedia 「Ayumi.」別名 織姫よぞら · 主にPCゲーム主題歌 · 2027-01-23 B.G.M Live!!「BACKLOG」) — 아이돌 아님.
#  ② 下北沢CLUB251 2027-01-08 「カレンちゃん生誕祭2027」· 柴崎mod「Chaos is Me」vol.14 · 대반 라이브 밴드:
#     カレンちゃん生誕バンド(생일 기념 비상설 밴드 · LivePocket 'Karen-chan Birthday Band') · 人喰いチャウチャウズ(バンド · buppan 분류 'バンド' · 2026-12-31 なんちゃらフェス 출연).
#  ③ アニソン·歌謡·록·비주얼계 가수·뮤지션·퍼포머:
#     大谷萌(アニソン歌手 · あさがやドラム 기획) · 有佐美ひより(声優·歌手·작사가 宇佐美日和 · X @hiyori_usami) · 藤野あさひ(嶋田あさひ)(女優·歌手 · ja.wikipedia「嶋田あさひ」) ·
#     桜町たろ(舞台役者·퍼포머 · X @sakuratarosan · 元秋葉原ディアステージ) · 宮崎りゅう(パークラ 「THE PARTY CLIMAX JAPAN」멤버·元ディアステージ · WEBザテレビジョン) · BOZO(DJ·株式会社ディアステージ 스태프 · dearstage.co.jp/artistall/bozo) ·
#     ひらたあや(秋葉原カリガリ)(脚本家·연출가·배우 · 元劇団四季 · foriio) · 眠りにつくまで付き合って(俳優 山崎大輝의 솔로 음악 프로젝트 · AniTone Music 2026-12-15 · ja.wikipedia 山崎大輝 別名義) ·
#     ヤミテラ(ヴィジュアル系バンド · 공식 yamitera.net · vkdb.jp band · X @yamitera_) · るん(シンガーソングライター 2000년생·오키나와 · TuneCore Japan) ·
#     SU(힙합 아티스트 · TOKYO MX 보도자료 2026-09-24 · ゲルぴよ公式) · 森永。(明治)(うたいて/싱어 · WONDER WORLD vol.18 출연진 · Utaite DB · 공식 웹 프로필 미확인) ·
#     一騎(大人のアニソンカラオケBAR「サクラ7」점주·퍼포머 小出咲子 · CAMPFIRE · 2027-02-21 一騎&星海しおり 合同バースデーLIVE) · Re.ripe(오사카 4인조 밴드 · X @re_ripe · Mudia '4ピースバンド' · MINAMI WHEEL 2026) ·
#     沢口かなみ(振付師·댄서 · Pomu Dance Academy 主宰 · SPVRK · ダンス 교실 기획이라 공연 아님).
#  ⑥ ラウンド25 성분: 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 없음(테스트 확인) ·
#     전원 blank(미커버) → artist 전환 시 분모만 −19 · artist+underground 금지 가드 준수(category 도 artist).
ROUND25SCAN_NON_IDOL_ARTIST = (
    "レイヤマダ", "沢口かなみ", "カレンちゃん生誕バンド", "人喰いチャウチャウズ", "大谷萌", "有佐美ひより", "藤野あさひ(嶋田あさひ)", "桜町たろ", "宮崎りゅう", "BOZO", "ひらたあや(秋葉原カリガリ)",
    "眠りにつくまで付き合って", "ヤミテラ", "Ayumi.(織姫よぞら/オリヒメヨゾラ)", "るん", "SU", "森永。(明治)", "一騎", "Re.ripe",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND25SCAN_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND25SCAN_NON_IDOL_ARTIST})
# 2026-12-31 라운드26 스캔 — 비아이돌 high 17팀 → artist(전원 blank · 분모만 −17).
#  ① 声優·俳優·舞台·ミュージカル:
#     片岡あづさ(榎あづさ)(声優·舞台女優·歌手 · EARLY WING · ja.wikipedia「片岡あづさ」1988-03-16생 · 2013-08~2025-09 예명 榎あづさ → 2025-10-01 복귀 · おねがいマイメロディ 夢野歌役 · X @adusa_kinoko) ·
#     河合国広(俳優·ミュージカル俳優 · フリー·行政書士 · X @kuni0617 · 渋谷のラジオ 공식 note 2024-02-06) ·
#     千葉健玖(俳優 · 劇団スタジオライフ 12期生 · CoRich舞台芸術 프로필 · 2027-03『よくできた女』출연 · X @Journey1012) ·
#     瀬音りな(声優 · LEOPARD STEEL · TVアニメ「シャドウバース」「Turkey!」· X @isenonjp) ·
#     浜崎七海(声優 · 81プロデュース · 元IBERIs&(2026-04-18 활동 종료) · 오리콘 프로필 · 2027-01-25「ねむねむともだちとーく vol.11」) ·
#     濱咲友奈(元AKB48 Team 8 滋賀県代表·女優 · 공식 표기 濵咲友菜/濱咲友菜 · ORICON 2001-08-20생 · 2023-04 졸업 · スポニチ 2026-07-31 · 2027-02-04 ひろろフェス Vol.1).
#  ② 歌手·시 singer-songwriter·퍼포머·댄서:
#     珠希美いな(Mii)(ピアノ弾き語りシンガーソングライター · Ameba 프로필 · YouTube @tamakimiina-dayo) · 波音羊(2.5次元シンガーソングライター · SHOWROOM 프로필 · Mudia) ·
#     柊木あずみ(元さくらシンデレラ·フリータレント · Ameba 2023-11-09 졸업 · CAMPFIRE) · 真田林佳(志之田佳林)(舞台女優·歌謡曲アーティスト · enpedia·ORICON) ·
#     江織杏(シンガー · Apple Music·Billboard JAPAN 아티스트 페이지) · 小日向はる(女優·元あぴゅるむ 旧芸名 陽菜菜々羽 · 日刊スポーツ 2026-12-09) ·
#     にしじままい(アニソン歌手·シンガーソングライター「舞々」· 공식 사이트 · TuneCore Japan) · イマイマイ(エンターテイナー·ミュージシャン · TuneCore Japan) ·
#     綺星うき(コスプレイヤー·衣装制作 · X @uki_kabo) · ゆずぴょん(コスプレイヤー·パフォーマー · lit.link/pyooonchan) ·
#     貝賀琴莉(タレント·俳優·モデル · ゼロイチファミリア · 元#よーよーよー · ORICON 2026-12-11).
#  ③ 라운드26 성분: 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 없음(테스트 확인) ·
#     전원 blank(미커버) → artist 전환 시 분모만 −17 · artist+underground 금지 가드 준수(category 도 artist).
ROUND26SCAN_NON_IDOL_ARTIST = (
    "片岡あづさ(榎あづさ)", "河合国広", "千葉健玖", "瀬音りな", "浜崎七海", "濱咲友奈", "珠希美いな(Mii)", "波音羊", "柊木あずみ", "真田林佳(志之田佳林)", "江織杏", "小日向はる", "綺星うき",
    "ゆずぴょん", "にしじままい", "イマイマイ", "貝賀琴莉",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND26SCAN_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND26SCAN_NON_IDOL_ARTIST})
# 2026-12-31 라운드27 스캔 — 비아이돌 high 6팀 → artist(전원 blank · 분모만 −6).
#  ① グラビア·タレント·モデル·俳優·밴드:
#     百瀬せいな(グラビアアイドル·タレント · 元ひめもすオーケストラ 2026-02-27 최종 라이브 · mewd 인터뷰 2026-05-29 '現在はグラビアを中心に' · 1st写真集『ももせ、いいな。』2026-10-30 · X @momose_seina) ·
#     葵くみ(元프로야구 치어리더·탤런트 · X @___gumisuki · 2026-12-31 LUV 퇴소·撮影会/バーイベント · 아이돌 그룹 소속 없음 · 경계선) ·
#     三隅一輝(元BMK 멤버·솔로 歌手 · ORICON NEWS 2000-06-10생 岐阜県 · BMK 2025-01-31 해산 · 2027-01-30 FULL PUSH Vol.46 솔로 출연 · 경계선) ·
#     T-AR'S DROP(ガールズロックバンド · 전원 여배우 · ORICON 앨범『脚修羅』2026-03-29 · Ratspack Records) ·
#     たかはら さくら(モデル·배우 · 100スタ撮影会 공식 프로필 1999-04-14생 '普段はお芝居をしています' · 2027-01-07 音喜利 출연 · 경계선) ·
#     松本みいな(横山みい奈)(グラビアアイドル·タレント · 元Ange☆Reve·元Neo Standard·元EMNee · X @miina_matsumoto/@miina_yokoyama · 경계선).
#  ② 라운드27 성분: 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 없음(테스트 확인) ·
#     전원 blank(미커버) → artist 전환 시 분모만 −6 · artist+underground 금지 가드 준수(category 도 artist).
ROUND27SCAN_NON_IDOL_ARTIST = (
    "百瀬せいな", "葵くみ", "三隅一輝", "T-AR'S DROP", "たかはら さくら", "松本みいな(横山みい奈)",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND27SCAN_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND27SCAN_NON_IDOL_ARTIST})
# 2026-12-31 라운드28 스캔 — 비아이돌 high 2팀 → artist(전원 blank · 분모만 −2) + ECLAT 댄서 분리 1명.
#  ① KAITO — 歌い手グループ めろんぱーかー(MEROPRO) 멤버 KAITO 의 솔로 라이브. X @KAITOSTORY_777 oembed 200(81.2K) '闇の炎を宿したダークヒーロー… #KAITOストーリー … めろぱか(@meropaka_info)' ·
#     YouTube @kaito199 · 공식 meropaka.com(KAITO 2nd 솔로 원맨 2027-01-05 白金高輪SELENE b2 2부제) · 2027-01-13 CHERISH(下北沢ERA) — 歌い手·YouTuber 그룹 멤버(아이돌 그룹 아님 · 경계선).
#  ② スウィーティ！ — 오사카 싱어송라이터. X @sweetie_genki oembed 200(2.6K) '根がパンク、出力はポップ…ギター、キーボード、作詞作曲' · 2027-02-06 おつかれいんたーねっとふぇす(日本橋Pollux Theater) 출연 — 인디 뮤지션(아이돌 아님 · 경계선).
#  ③ Ayaka（ECLAT） — 2027-02-06 ECLAT Vol.2(世界館 · ticketdive.com/event/eclat2) 댄스 쇼케이스 라인업 'Ayaka'.
#     TicketDive 공식 상세 「このステージに立つのは、それぞれが“主役”として輝くダンサーたち。」 · 동 이벤트 라인업 102명 전원 artist(라운드8·11·22 에서 AYAKA 만 동명 충돌로 보류돼 있었다) ·
#     2027-01-17 アイ♥ゲキ 라인업 'AYAKA'(haneul 아야카 · 공식 X @Ayakaclover888)와 동일인이라는 근거 없음 → 이벤트 라인업 표기를 'Ayaka（ECLAT）' 로 분리(LINEUP_NAME_FIX_BY_EVENT)해 artist 행으로 둔다(프로필 AYAKA 와 연결 0).
#  라운드28 성분: 초등학생 이하 확인 0건 · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 · 전원 blank(미커버) → 분모만 −2 · artist+underground 금지 가드 준수(category 도 artist).
ROUND28SCAN_NON_IDOL_ARTIST = (
    "KAITO", "スウィーティ！",
)
ROUND28_DUP_SPLIT_ARTIST = ("Ayaka（ECLAT）",)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND28SCAN_NON_IDOL_ARTIST + ROUND28_DUP_SPLIT_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND28SCAN_NON_IDOL_ARTIST + ROUND28_DUP_SPLIT_ARTIST})

# 2027-01-01 오사카 빈 프로필 50팀 보강 — 오사카 지역 빈 팀 중 확인된 비아이돌 20팀(target_type=artist 16 · character 4)을 정정.
#  · artist 16 (전원 idol 이벤트 출연 표기로만 잡혀 있던 비아이돌 — 공식 X·공식 사이트·프로필 확인 · 분모만 −16):
#    · あかね — X @aknx1x2x7x 프로필 200(3,470) 'あかね@ロックシンガー' '東京拠点のロックシンガー' · 공식 YouTube xxakn1207xx · anison.info 大阪府出身 · 2027-01-03 激熱紅白2027 주최자. 록 싱어(아이돌 아님).
#    · たかりな — 歯科衛生シンガー · YouTube @takarinadental · artspot.live 프로필(兵庫県姫路市出身) · Eggs dhxartist 'ソロシンガー' · 激熱紅白2027 출연. 싱어송라이터(아이돌 아님).
#    · 蟹江敬子 — X @KcoKanye 프로필 200(8,215) '蟹江敬子@Sheglapes' 'メタルバンド@sheglapes Vo&法螺貝' · linktr.ee/kco.kanye · 大人向けアイドル를 자칭하는 밴드 보컬·퍼포머(아이돌 그룹 아님 · 경계선).
#    · 尾形春水 — X @harunaogatajp 프로필 200(37,272) 'はーちん（尾形春水）' '@FHP_JP プロデューサー' · lit.link/harunaogatajp · 元モーニング娘。 (1999-02-15 大阪府出身) · 2026-10 FULL HOUSE PROJECT 프로듀서 · 2027-03-22 IDOL COLLECTION FESTIVAL 출연. 가수·유튜버·프로듀서(아이돌 아님 · 경계선).
#    · LYL — X @LYL_BAND 프로필 200(3,584) 'LYL-リル- サキュバスとねこたちによる摩訶不思議な演奏＆踊りのガールズバンド' · lit.link/lyl2024 · Vo.羽生ゆか @yukanyun_ Gal.にょん @nyonokookooko Ba.西園寺くるみ @krm_bass082 Dt.けいくん @doutei_red Dance.おっけー☆まつり @OK_matsuri. 걸즈밴드(아이돌 아님).
#    · Eye(@_Eye_0_) — Eventernote actors 85965(あい). 클럽·일렉트로닉 무대(GOLD DISC·NIGHT HIKE 2026 幕張メッセ·KMNPARTY 渋谷WOMB·GAL+ clubasia·表参道WALL&WALL)에 서는 DJ/뮤지션 — 아이돌 아님.
#    · 川村玲奈 — X @reina_kawamura6 프로필 200(55,559) 'アイムエンタープライズ所属の声優' · 学園アイドルマスター 篠澤広役 · 大阪府出身 · 2027-03-14 学園アイドルマスター リリースイベント 출연. 성우(아이돌 아님).
#    · 橘めい — 一家Dumb Rock! 보컬캐스트 橘めい（Gt.&Vo. 須賀蕾叶役） · ブシロードミュージック 2026-12-12 1st GIG 프레스릴리스 · CDJournal. 성우(아이돌 아님).
#    · 涼泉桜花 — 一家Dumb Rock! 보컬캐스트 涼泉桜花（Gt.&Vo. 馬橋心玖役） · 위 프레스릴리스·CDJournal. 성우(아이돌 아님).
#    · 薬師寺李有 — millsage 汐見蛍（key,vo／CV.薬師寺李有） · CDJournal millsage. 성우(아이돌 아님).
#    · 仲町あられ·宮永ののか·峰月律·藤都子·千石ユノ — BanG Dream! 夢限大みゅーたいぷ 멤버 5인(그룹 행은 이미 target_type=character·category null) · 2027-03-06 夢限大みゅーたいぷ 2nd Album リリースイベント(アニメイト大阪日本橋·eventernote 496156/496157) 멤버 표기. 실연 밴드 멤버·성우(아이돌 아님).
#    · Lisa — 이 행의 출처는 포털 1건(2027-02-06 ECLAT Vol.2·世界館 ticketdive.com/event/eclat2) · 라운드28 확정대로 ECLAT 라인업 댄서 전원 artist · 같은 정규화 이름의 COUNTDOWN JAPAN 26/27 LiSA(가수)도 artist — 어느 쪽이든 아이돌 아님.
#    · 環 — X @TAMAKI_Andante 프로필 200(173) '環' '@Cafe_Andante' 'チェキとか写メとか #環zip' · 카페&바 Andante(大阪日本橋) 캐스트로 체키·사메회 중심 활동 · 2027-02-06 wkwk★Internet_fes·おつかれいんたーねっとふぇす(LivePocket mz8pi) 'Tamaki/環' 출연 — 메이드카페·체키계 퍼포머(아이돌 그룹 아님 · 경계선).
#    · ようよう — 淀川蘭子 공식 사이트 https://yodogawaranko.amebaownd.com/ '大阪生まれ大阪育ち、元ミス道頓堀！…新人演歌歌手【淀川蘭子】' · アカデミー・エンターテイメント '歌手／MC／マルチタレント' · Eventernote 표기 'ようよう(淀川蘭子)'. 연가가수·MC(아이돌 아님).
#  · character 4 (BanG Dream!·蓮ノ空女学院 유닛 · category null):
#    · DOLLCHESTRA — 蓮ノ空女学院スクールアイドルクラブ 유닛 (2027-03-14 蓮ノ空 ニューシングル リリースイベント 大阪 · eventernote 504841) · 같은 그룹 행 '蓮ノ空女学院スクールアイドルクラブ'는 이미 character.
#    · みらくらぱーく！ — 蓮ノ空女学院スクールアイドルクラブ 유닛 (위 이벤트 504841 라인업).
#    · 一家Dumb Rock! — BanG Dream! Our Notes 밴드 · X @DumbRock_ofc 프로필 200(31,747) · bang-dream.com/artist/ikka-dumb-rock/ · 2027-03-07 難波御堂筋ホール 릴리스 이벤트 출연.
#    · millsage — BanG Dream! Our Notes 밴드 · X @millsage_ofc 프로필 200(40,000) · bang-dream.com/artist/millsage/ · 위 이벤트 503497/503498 출연.
#  성분: 초등학생 이하 확인 0건(전원 성인·성우·밴드) · 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 · 전원 blank(미커버) → artist 16·character 4 전환 시 분모만 −20 · artist+underground 금지 가드 준수(category artist/None).
ROUND29SCAN_OSAKA50_NON_IDOL_ARTIST = (
    "あかね", "たかりな", "蟹江敬子", "尾形春水", "LYL", "Eye(@_Eye_0_)", "川村玲奈",
    "橘めい", "涼泉桜花", "薬師寺李有", "仲町あられ", "宮永ののか", "峰月律", "藤都子", "千石ユノ", "ようよう",
    "Lisa", "環",
)
ROUND29SCAN_OSAKA50_CHARACTER = (
    "DOLLCHESTRA", "みらくらぱーく！", "一家Dumb Rock!", "millsage",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND29SCAN_OSAKA50_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND29SCAN_OSAKA50_NON_IDOL_ARTIST})
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "character" for n in ROUND29SCAN_OSAKA50_CHARACTER})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): None for n in ROUND29SCAN_OSAKA50_CHARACTER})

# 2027-01-01 오사카 잔여 8팀 마무리 — 유키 실시간 X 점검 결과를 공개 원문(fxtwitter·공식 사이트·공식 스케줄)으로 교차 검증.
#  · artist 3 (오사카 분모 −3 · 전원 blank · 초등학생 이하 확인 0 · artist+underground 금지 가드 준수):
#    · ぷかり — 日本橋 Cafe Andante(お屋敷メイドカフェ) 재직 메이드.
#      X @Pukari_Andante 프로필 200(165) 'お帰りなさいませ☕️ @Cafe_Andanteでお給仕してます！ぷかり🫧です！|DMはお店管理' ·
#      Cafe Andante 공식 시프트 https://andante.jp/ftschedule221/schedule.cgi (2027-01-01 확인) 2027년 1월 5·6·10·11·15·16·23·25·30·31일 'ぷかり' 근무 ·
#      LivePocket mz8pi(2027-02-06 日本橋Pollux Theater おつかれいんたーねっとふぇす 20:15) 출연 ·
#      環 @akgntmk 2026-12-16 '★出演者一覧★' https://x.com/akgntmk/status/2133174910533206327 에 'ぷかり@Pukari_Andante' 표기
#      → 라운드29 環(같은 Cafe Andante 캐스트)과 동일 기준 artist(메이드카페 캐스트 · 아이돌 그룹 아님 · 경계선).
#    · みりあ — 같은 日本橋 Cafe Andante 메이드.
#      Cafe Andante 공식 시프트 https://andante.jp/ftschedule221/schedule.cgi (2027-01-01 확인) 2027년 1월 3·6·7·12·15·17·19·22·24·27·31일 'みりあ' 근무 · 1/24 '★みりあ生誕祭★' ·
#      LivePocket mz8pi 출연 · 環 @akgntmk 2026-12-16 '★出演者一覧★' https://x.com/akgntmk/status/2133174910533206327 에 'みりあ@Miria_andante' 표기 ·
#      @Miria_andante 는 2027-01-01 공개 API 404(비공개·명의변경 가능) → 공식 가게 시프트·공연 원문으로 교차 확인. 環·ぷかり와 같은 기준 artist.
#    · ReNa — 도쿄 스리피스 록 밴드. Eggs https://eggs.mu/artist/ReNa_band '東京都スリーピースロックバンド！' (2027/01/14 NorEverHero vol.1 アメリカ村BEYOND · 2027/01/21 開拓者たちよ Vol.5 LIVE labo YOYOGI) ·
#      2027-01-14 NorEverHero vol.1 포스터 https://x.com/PhanSt_official/status/2131735828074254704 (3인조 밴드 사진) ·
#      アメリカ村 BEYOND 공식 스케줄 https://www.beyond-osaka.jp/schedule/detail/58210 '[ACT] Phantom Style / ReNa / 令和黎明期 / ender:tic / ベアディーコリー' — 같은 공연 다른 4팀은 이미 전원 artist → 밴드 artist.
#  · 보류 4팀(프로필·사진·개인 SNS 생성 0 · 오사카 분모 유지 · 사유만 기록 — 다음 라운드에서도 재생성 금지):
#    · Me:voyage — 株式会社RAVE(@RAVE_info 2026-12-01 https://x.com/RAVE_info/status/2127830499238486413 '大阪発 6人組ガールズグループ(コラボユニット)…2027年2月7日 大阪アイドルパレードにてお披露目決定！ #TOPMODELSCHOOL #ミーボヤージュ') ·
#      TOP MODEL SCHOOL(보호 플래그 팀 · hidePhotosAndMemberX · excludeFromRanking) 관련 유닛이고 팀 계정·공식 프로필 미확인 → TOP MODEL SCHOOL 보호 기준과 동일하게 프로필 생성 보류(미성년 가능성).
#    · みう — 12세(2026-05-05 촬영 감독 블로그 'アイドルの みう (12)ちゃん @miu_tan10_08') · X @miu_tan10_08 은 비공개(공개 API 404) · 보호자 관리 소녀 아이돌 → 미성년 보호: 프로필·사진·개인 SNS 생성 금지, 보류.
#    · みちゆ — idolgenba 2027-01-14 心斎橋FairyTalesOsaka 'てんてこまい！〜みつめまい改名記念SP〜' 라인업 표기(2026-10-24 北堀江club vijon 표기도 동일) 이나
#      공식 TIGET 545416 출연자는 'みちゅ(メイドカフェccoちゃ)' — 동일인 여부·프로필·공식 X 미확인 → 보류(유키 원문 재확인에서도 확실한 근거 없음).
#    · りのん — 2027-01-15 FANJ twice KAMuRO 雪城みこ生誕公演 TicketDive '【GUEST ACT】 りのん' ·
#      동명이인 후보 다수(多田梨音 @nonnon_rinon Seventeen 모델 2008.6.7·18세 / 空音りのん @onemuse_rinon わんみゅーず！ 16세 / 音瀬りのん MeluCharm) → 본인 특정 불가 ·
#      미성년 가능성 있어 프로필·사진·개인 SNS 생성 금지, 보류.
#    · カナちゃん🍑 — 2027-01-09 LIVE HOUSE KuRaGe Alice girl's F4 1周年記念LIVE '신인 모델 カナちゃん'(미성년 · 어린이撮影会) → 기존 보호 보류 유지(변경 없음 · 프로필·사진·SNS 생성 0).
ROUND30_OSAKA8_NON_IDOL_ARTIST = ("ぷかり", "みりあ", "ReNa")
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND30_OSAKA8_NON_IDOL_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND30_OSAKA8_NON_IDOL_ARTIST})
# 2027-01-01 도쿄 빈 팀 1차 배치 — 도쿄 빈 idol 팀 88팀 비아이돌 정정(artist 87 · character 1 · 전원 blank · 랭킹 겹침 0 · 분모만 −88).
#  각 클러스터의 공개 공식 출연 페이지 근거는 바로 위 주석 참조. artist+underground 금지 가드 준수(category 도 artist/None).
# 2027-01-01 도쿄 빈 팀 1차 배치 — THE IDOLM@STER SideM PRODUCER MEETING ～AJewelholIc!!!～ DAY1/DAY2 (2027-03-13·14 京王アリーナTOKYO, Eventernote 492700/492701) 출연 35명. 공식 프랜차이즈 이벤트의 성우(声優) 캐스트로 아이돌 그룹·멤버가 아님 → artist. 랭킹(data/idol_member_followers.json) 팀·멤버명 겹침 0 · 전원 blank(미커버) → 분모만 −35 · artist+underground 금지 가드 준수(category 도 artist).
ROUND31_SIDEM_SEIYUU_ARTIST = (
    "古畑恵介", "矢野奨吾", "中島ヨシキ", "中田祐矢", "伊東健人", "伊瀬結陸", "児玉卓也", "千葉翔也",
    "増元拓也", "宮﨑雅也", "寺島惇太", "小松昌平", "小林大紀", "山谷祥生", "榎木淳弥", "比留間俊哉",
    "永塚拓馬", "永野由祐", "汐谷文康", "浦尾岳大", "深町寿成", "渡辺紘", "濱健人", "濱野大輝",
    "熊谷健太郎", "狩野翔", "白井悠介", "益山武明", "神原大地", "笠間淳", "菊池勇成", "野上翔",
    "駒田航", "高塚智人", "バレッタ裕",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_SIDEM_SEIYUU_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_SIDEM_SEIYUU_ARTIST})
# 2027-01-01 도쿄 빈 팀 1차 배치 — アイドルマスターSideM 은 게임·미디어믹스 프랜차이즈(성우 유닛·캐릭터 콘텐츠) — 다른 아이돌마스터/アイカツ 프랜차이즈 행과 같은 기준으로 character(category null). 분모만 −1.
ROUND31_SIDEM_FRANCHISE_CHARACTER = (
    "アイドルマスターSideM",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "character" for n in ROUND31_SIDEM_FRANCHISE_CHARACTER})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): None for n in ROUND31_SIDEM_FRANCHISE_CHARACTER})
# 2027-01-01 도쿄 빈 팀 1차 배치 — 舞台『ガールズバンドクライ』(2027-03-21~28 サンシャイン劇場, Eventernote 499099) 출연 캐스트 9명 + 애프터토크 게스트 7명(理名·夕莉·朱李·近藤玲奈·松岡美里·漆山ゆうき·宮白桃子 — 같은 페이지 기재). 무대 배우·성우·밴드 보컬 → artist. 랭킹 겹침 0 · 전원 blank → 분모만 −16.
ROUND31_GBC_STAGE_CAST_ARTIST = (
    "七木奏音", "高瀬くるみ", "佐當友莉亜", "十味", "水野花梨", "上野未愛", "斎藤愛莉", "生田輝",
    "平田広明", "理名", "夕莉", "朱李", "近藤玲奈", "松岡美里", "漆山ゆうき", "宮白桃子",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_GBC_STAGE_CAST_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_GBC_STAGE_CAST_ARTIST})
# 2027-01-01 도쿄 빈 팀 1차 배치 — 「アイカツスターズ！10th Live Tour ～アイカツ☆ステップ！～」(2027-03-28 Shibuya LOVEZ, Eventernote 501975/501976) 출연 성우·아티스트. 애니메이션 프랜차이즈의 성우 캐스트·주제가 아티스트 유닛(AIKATSU☆STARS!) → artist. 분모만 −6.
ROUND31_AIKATSU_10TH_ARTIST = (
    "藤城リエ", "未来みき", "松永あかね", "木戸衣吹", "逢来りん", "AIKATSU☆STARS!",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_AIKATSU_10TH_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_AIKATSU_10TH_ARTIST})
# 2027-01-01 도쿄 빈 팀 1차 배치 — 성우 이벤트 출연 확인 → artist: 学園アイドルマスター『氷渡香名江 1st Single』リリース記念イベント (2027-03-06 アニメイト秋葉原, Eventernote 500469) 春咲暖 · TVアニメ『生徒会にも穴はある！』Blu-ray&DVDリリースイベント (2027-03-14, Eventernote 502792) 白石晴香·河野ひより · ALiCE Eyez All-Star Live 2027 WHITE DAY (2027-03-14 アニメイトシアター, LivePocket aliceeyez202703 · Marine Entertainment 声優ガールズユニット) 風間万裕子·紫月杏朱彩·田中那実 · タタラの唄姫 桜花妖錬20式部隊 単独ライブ 再結-SAIYUI- (2027-03-22 秋葉原P.A.R.M.S, Eventernote 505476 · 劇団飛行船) 河内美里·佐倉初·鶴見萌·安藤千伽奈·西葉瑞希·中﨑花音. 전원 blank · 랭킹 겹침 0 · 분모만 −12.
ROUND31_SEIYUU_EVENT_ARTIST = (
    "春咲暖", "白石晴香", "河野ひより", "風間万裕子", "紫月杏朱彩", "田中那実", "河内美里", "佐倉初",
    "鶴見萌", "安藤千伽奈", "西葉瑞希", "中﨑花音",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_SEIYUU_EVENT_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_SEIYUU_EVENT_ARTIST})
# 2027-01-01 도쿄 빈 팀 1차 배치 — AGESTOCK2027 in 国立代々木競技場第一体育館 (2027-03-07, Eventernote 499543 · 공식 https://2027.agestock.jp/): 井上裕介(NON STYLE)=MC(お笑い芸人) · 岩田絵里奈=フリーアナウンサー MC · 中川紅葉=公式アンバサダー(공식 사이트 nakagawakureha.com 'Artist / Actress / Model') → artist. 분모만 −3.
ROUND31_AGESTOCK_ARTIST = (
    "井上裕介(NON STYLE)", "岩田絵里奈", "中川紅葉",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_AGESTOCK_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_AGESTOCK_ARTIST})
# 2027-01-01 도쿄 빈 팀 1차 배치 — 공개 공연 페이지·공식 사이트로 비아이돌 뮤지션·밴드·가수 확인 → artist: UVERworld (Eventernote 501883 LIVE HOUSE TOUR 2027 · uverworld.jp) · GENERATIONS from EXILE TRIBE (LDH dance&vocal group) · 三月のパンタシア (Eventernote 501047 ワンマンライブ 2027-03-27 Spotify O-EAST) · アイナ・ジ・エンド (タワーレコード渋谷 2027-02-23 · 元BiSH 솔로 가수) · 春ねむり (TIGET 544719 ワンマンライブ 2027-01-10 吉祥寺SHUFFLE · harunemuri.love) · オワリカラ (TicketDive owarikara_19 19年目のリクエストワンマンライブ 2027-03-13 下北沢CLUB Que) · NoGoD (TicketDive world-end-16 横浜BAYSIS 2MAN SHOW 2027-03-28) · 五條真由美 (Eventernote 506819 shibuya eggman アニソン 이벤트 · 아티스트) · 田中聖a.k.a.JOKER (idolgenba f7c17218 下北沢Flowers Loft 2027-01-10 · 元KAT-TUN 뮤지션) · ROLLY (TicketDive 新宿グラムシュタイン 2027-02-17 · 록 가수) · ロボット頭 (Eventernote 505292 ワンマンライブ 2027-03-22 渋谷La.mama '歌・アコーディオン') · 葡萄畑バンド (LivePocket ue4v_ 'Vineyard Band' · 밴드) · 片岡あづさ·片岡あづさ 他 (LivePocket pxpm6/p3v13 KATAOKA AZUSA BIRTHDAY LIVE 2027 2027-03-14 · EARLY WING 소속 성우·무대여배우·가수) · HACHI(RK Music) (Eventernote 505745 5th ALBUM『NOCTILICA』릴리스 이벤트 2027-03-23 · 가수). 전원 blank · 랭킹 겹침 0 · 분모만 −15.
ROUND31_MUSIC_ARTIST = (
    "UVERworld", "GENERATIONS from EXILE TRIBE", "三月のパンタシア", "アイナ・ジ・エンド", "春ねむり", "オワリカラ", "NoGoD", "五條真由美",
    "田中聖a.k.a.JOKER", "ROLLY", "ロボット頭", "葡萄畑バンド", "片岡あづさ", "片岡あづさ 他", "HACHI(RK Music)",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_MUSIC_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND31_MUSIC_ARTIST})
# 2027-01-01 도쿄 빈 팀 2차 배치 — 공개 공식 출연·발매 페이지로 비아이돌 확인 → artist 25팀(전원 blank · 랭킹 팀·멤버명 겹침 0 · 분모만 −25).
#  · ROUND32_GAME_MUSIC_ARTIST (2): 타워레코드渋谷 239380(2027-02-28 「ロマンシング サガ3 デスティニーユナイテッド Original Soundtrack」 발매기념 토크&연주회 — 出演: 伊藤賢治（作曲家）…) ·
#    SQUARE ENIX 공식 https://www.jp.square-enix.com/music/sem/page/saga_rs3r_ost/ (作曲家·伊藤賢治氏 프로듀스 게임 사운드트랙) → 게임 음악·작곡가 artist.
#  · ROUND32_METAL_FEST_ARTIST (5): TicketDive https://ticketdive.com/event/EhDinpqBGIJhytcluptR Noisy Music Festival VOL.ACT9 全世代メロディックメタルフェス(2027-03-21 下北沢LIVEHOLIC) —
#    상세 '全バンド40分ステージ' · 밴드 X @seventhson_jp·@aommetal·@Wolves_jpn·@TEAM_VRAIN · 주최자 X @takehiro0819('たけに変わりました.') → 메탈 밴드 4팀 + 주최자 artist.
#  · ROUND32_MAIDBAR_VINEYARD_ARTIST (8): LivePocket https://livepocket.jp/e/ue4v_ 「葡萄畑＆ゆうかﾁｬﾝ卒業ライブ〜生まれ変わってもまたメイドになりたい〜」(2027-03-20 大塚MEETS · 販売元 今夜、葡萄畑で) —
#    공식 숍 https://budoumaid.base.shop/ 'メイドバー 今夜、葡萄畑で' · maidcafe-guide https://maidcafe-guide.com/2026/06/26/maidcafe-guide-konyabudoubatakede-20260605/ 'ゆうかチャン=運営主' ·
#    같은 라인업 葡萄畑バンド 는 1차 배치 artist 처리 → 메이드바 캐스트 artist(라운드30 Cafe Andante 메이드와 같은 기준). ※ 같은 라인업 'むい'는 랭킹 멤버(きゅんﾀﾋに一生を!? · @ne_mui_mui_)와 동명 → 분모 유지·보류.
#  · ROUND32_SINGER_ARTIST (3): 我生 — Eggs/GIGGS https://giggs.eggs.mu/artist/z06Rd1hGQpS8bG0krTf2Ug · buppan https://buppan.app/events/evergreen-4-loftheaven-2027-01-14 'J-POPシンガーソングライター' ·
#    LivePocket 270114 evergreen vol.4(2027-01-14 LOFT HEAVEN, 小林柊矢·荒木一仁과 같은 싱어송라이터 라인). ·
#    音羽-otoha- — 공식 https://otohaofficial.com/profiles 'シンガーソングライター' · ja.wikipedia · 타워레코드渋谷 238442 리스이벤트(2027-02-11). ·
#    LOCO — TIGET https://tiget.net/events/542513(2027-01-17 クラブドロシー) '江古田ゆかりのリアルシンガー VS バーチャルシンガー … 出演者全員が現地生歌唱' → 歌い手.
#  · ROUND32_BAND_ARTIST (2): Have a Nice Day! — ja.wikipedia '日本のロックバンド' · ASOBiZM https://asobizm.co.jp/artists/ · TicketDive DtW2703(2027-03-01 下北沢シャングリラ, RAY GROOVE SET 과 対バン). ·
#    MAMA. — buppan https://buppan.app/artists/MAMA. 'ヴィジュアル系バンド' · TicketDive world-end-14 ギャロ十七周年祭 2MAN SHOW(2027-03-05 池袋BlackHole).
#  · ROUND32_ENKA_ARTIST (3): 日本コロムビア「Neoこぶし」https://columbia.jp/artist-info/mochizukiluca/live/95108.html 電脳演歌祭 Vol.01(2027-03-07 吉祥寺SHUFFLE) —
#    LIVE: 呼魂ひかり(AI演歌歌手) · 望月琉叶(演歌歌手·コロムビア公式) · ENKA GIRLS REVOLUTION / DJs: プロハンバーガー巨匠&サイバー凡人 · 御庭番(DJ) → 3팀 artist.
#  · ROUND32_COMEDIAN_ARTIST (1): 響 — TIGET https://tiget.net/events/550687 '芸人響の宣伝しまSHOWROOM'(2027-01-11 ワロップ放送局) 'お笑い芸人響と…' → お笑い芸人.
#  · ROUND32_THEATRE_ARTIST (1): 中西彩乃 — 縁劇ユニット流星レトリック 공식 https://ryuseirhetoric.jimdofree.com/reading-live/ 공연 캐스트(2024·2025) · Eventernote 504344 星レト新年会2027 출연 → 무대·낭독극 배우(1차 배치 舞台 캐스트 artist 와 같은 기준).
ROUND32_GAME_MUSIC_ARTIST = (
    "伊藤賢治", "ロマンシング サガ3",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_GAME_MUSIC_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_GAME_MUSIC_ARTIST})
ROUND32_METAL_FEST_ARTIST = (
    "Seventh Son", "The Art of Mankind", "The Oath of the Wolves", "VRAIN", "たけに変わりました。（主催者）",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_METAL_FEST_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_METAL_FEST_ARTIST})
ROUND32_MAIDBAR_VINEYARD_ARTIST = (
    "ゆうかﾁｬﾝ", "コユキ", "ｷﾞｽｷﾞｽ", "つくし", "ねぎぽぽ", "かのんちゃん", "西嵜", "らこ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_MAIDBAR_VINEYARD_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_MAIDBAR_VINEYARD_ARTIST})
ROUND32_SINGER_ARTIST = (
    "我生", "音羽-otoha-", "LOCO",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_SINGER_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_SINGER_ARTIST})
ROUND32_BAND_ARTIST = (
    "Have a Nice Day!", "MAMA.",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_BAND_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_BAND_ARTIST})
ROUND32_ENKA_ARTIST = (
    "呼魂ひかり", "望月琉叶", "御庭番",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_ENKA_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_ENKA_ARTIST})
ROUND32_COMEDIAN_ARTIST = (
    "響",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_COMEDIAN_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_COMEDIAN_ARTIST})
ROUND32_THEATRE_ARTIST = (
    "中西彩乃",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_THEATRE_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND32_THEATRE_ARTIST})
# 2027-01-01 도쿄 후속 정리 — ヴィジュアル系 록 밴드 `ギャロ`(THE GALLO) → artist.
#  · 공식 사이트 http://9allo.jp/ (새해 ギャロ十七周年祭 WORLD’S END 2MAN SHOW 일정: 1/9 東高円寺二万電圧·1/21 池袋BlackHole·2/11 上野音横丁·3/5 池袋BlackHole·3/10 HOLIDAY SHINJUKU·3/28 横浜BAYSIS)
#  · Vif https://vif-music.com/2026/05/27/9allo-5/ 「バンド・ギャロ」「ヴィジュアル系バンド」 · buppan https://buppan.app/artists/ギャロ 「別名：THE GALLO ヴィジュアル系ロックパンク・メロコア・ハードコア」
#  · 팀 links.youtube https://www.youtube.com/@thegalloofficial = THE GALLO 공식. 7공연 중 6공연(Redo·ミスイ·KING·MAMA.·DazzlingBAD·NoGoD 과 2MAN)은 출연 전원 artist →
#  apply_artist_cat() 이 cat='chika' → 'artist' 자동 정정. 1/5 Bloom 13th Anniversary(출연 LIZA 는 idol)는 합동 공연이라 chika 유지.
ROUND33_VISUAL_KEI_BAND_ARTIST = (
    "ギャロ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33_VISUAL_KEI_BAND_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33_VISUAL_KEI_BAND_ARTIST})
# 2027-01-01 도쿄 빈 팀 3차 배치 — 공개 공식·음악 미디어 근거로 비아이돌 확인 → artist 6팀(전원 blank · 랭킹 팀·멤버명 겹침 0 · 분모만 −6).
#  · ROUND33B_BAND_ROCK_ARTIST (3): 2027-01-01 도쿄 빈 팀 3차 배치 — 공개 프로필·공연 페이지로 록/라우드록 밴드 확인 → artist. · Sleepless Endorphine: buppan https://buppan.app/artists/Sleepless%20Endorphine 'ロック' · 激ロック https://gekirock.com/news/2026/11/sleepless_endorphine_resail_records.php '"RISING LOUD ROCK BAND" … Re:Sail Records所属' (공식 X @slp_edp) · 2027-01-10 下北沢Flowers Loft出演. · アモロゼシア: buppan https://buppan.app/artists/アモロゼシア 'バンド・ロック 東京都' · 下北沢LIVEHOLIC 공식 스케줄 https://www.liveholic.jp/ 2027-01-14 hanataba Vol.3. · ガラクタ: buppan https://buppan.app/artists/ガラクタ 'バンド・ロック 4人' (공식 X @garakuta_band_) · Shibuya Milkyway 공식 스케줄 http://www.shibuyamilkyway.com/schedule/schedule/on/2027/01/ 2027-01-14 ベントベガス vol.13 CAST らそんぶる/ガラクタ/ファジーデイズ.
ROUND33B_BAND_ROCK_ARTIST = (
    "Sleepless Endorphine", "アモロゼシア", "ガラクタ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33B_BAND_ROCK_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33B_BAND_ROCK_ARTIST})
#  · ROUND33B_SOLO_SINGER_ARTIST (1): 2027-01-01 도쿄 빈 팀 3차 배치 — 高嶺百合: buppan https://buppan.app/artists/高嶺百合 '別名 Yuri Takane · 歌手 愛知県' (공식 X @yurinadeshiko) · 공식 사이트 https://yurinadeshiko.amebaownd.com/ 'レコ発·1stアルバム「百花繚乱」サブスク配信' · lit.link https://lit.link/en/takaneyuri 'うたうたい … Japanese singer' → 싱어송라이터 artist.
ROUND33B_SOLO_SINGER_ARTIST = (
    "高嶺百合",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33B_SOLO_SINGER_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33B_SOLO_SINGER_ARTIST})
#  · ROUND33B_MUSIC_UNIT_ARTIST (2): 2027-01-01 도쿄 빈 팀 3차 배치 — 공개 프로필·음악 미디어로 밴드/어쿠스틱 유닛 확인 → artist. · NICOLAS: buppan https://buppan.app/artists/NICOLAS 'ロックバンド · 東京都' · 공식 https://nicolas-psycho.com/live (NICOLAS ONEMAN「集会2027」2027-02-09 大塚Hearts+ · FC 悪童会) · e+ https://eplus.jp/sf/word/0000133673. · pod'z: 공식 https://podz.jp/profile/ '京都出身アコースティックユニット vo. hanna / gt.imai / pf.oto' · Skream! https://www.skream.jp/interview/2026/12/podz.php '京都発の3人組ユニット pod'z … バンド形態' (공식 X @podz_info).
ROUND33B_MUSIC_UNIT_ARTIST = (
    "NICOLAS", "pod'z",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33B_MUSIC_UNIT_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND33B_MUSIC_UNIT_ARTIST})
# 2027-01-02 새벽 빈 팀 배치 — 공개 공식·음악 미디어 근거로 비아이돌 확인 → artist 5팀(전원 blank · 랭킹 팀·멤버명 겹침 0 · 분모만 −5).
#  · ROUND34_COMEDIAN_ARTIST (1): 2027-01-02 새벽 빈 팀 배치 — お笑い芸人(コメディアン) 확인 → artist. · 株式会社グレープカンパニー 공식 프로필 https://grapecom.jp/talent_writer/tomidokoro/ 「トミドコロ TOMIDOKORO 出身地 千葉県松戸市 生年月日 1982年5月9日」 · ja.wikipedia トミドコロ (お笑い芸人) · X @daitomidokoro · 2027-01-12『楽遊アイドルフェス～新年SP～』ゲスト 출연.
ROUND34_COMEDIAN_ARTIST = (
    "トミドコロ",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND34_COMEDIAN_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND34_COMEDIAN_ARTIST})
#  · ROUND34_MUSIC_UNIT_ARTIST (1): 2027-01-02 새벽 빈 팀 배치 — 싱어송라이터 듀오(음악 유닛) 확인 → artist. · Eggs 공식 아티스트 페이지 https://eggs.mu/artist/yumegamirenai 「夢がみれない 東京都 ポップ / オルタナティブ … 東京発 シンガーソングライター二人組の新星音楽ユニット」 · idolgenba https://idolgenba.com/events/cf5fb234-4c63-4009-8012-8cc9217b03b8 「music shed sound x JUNCTION!! -for girls-」(2027-01-04 東中野music shed YES!) 라인업 mimiYu / 美翔 / 夢がみれない.
ROUND34_MUSIC_UNIT_ARTIST = (
    "夢がみれない",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND34_MUSIC_UNIT_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND34_MUSIC_UNIT_ARTIST})
#  · ROUND34_SINGER_ARTIST (3): 2027-01-02 새벽 빈 팀 배치 — 싱어/アーティスト 확인 → artist. · 藤沢夕夏: TuneCore Japan https://www.tunecore.co.jp/artists/yuuna.fujisawa 「藤沢夕夏 レースクイーンやモデル、タレント、司会業を経て音楽活動をスタート」 · X @yuunahime 「夕夏でユウナ 広島観光大使 … 元レースクイーン」 · Apple Music 아티스트 페이지 https://music.apple.com/jp/artist/藤沢夕夏/1469854519 · Instagram @yuuna_fujisawa · 2027-01-14 尼崎Scope「TOKYO KANSAI CONNECTION Vol.22」라인업 かすみん / 藤沢夕夏 (idolgenba e3831e3a). · 美翔: X @narumika0819 프로필 「美翔(旧NARUMI) 美翔(みか) シンガー。シンガーソングライター。ゴスペル。」 https://x.com/narumika0819 · 「美翔 LIVE Schedule 1/4(月) 東中野 music shed YES!!」 https://x.com/narumika0819/status/2138489864165396944 (idolgenba 동일 공연 라인업 美翔). · SILVER GIN-G: X 輪入道「千葉県香取市小見川のアーティスト SILVER GIN-Gさんと製作した楽曲、MVが公開されました」 https://x.com/rap_wanyu/status/2103153493133672644 · Instagram 村上 銀士 @gin_silver925 「『SILVER GIN-G』」 https://www.instagram.com/gin_silver925/ · YouTube「SILVER GIN-G - HERO feat.輪入道」 · 2027-01-11 WALLOP STUDIO「芸人響の宣伝しまSHOWROOM＆Wallop放送局１月」출연(TIGET 550687).
ROUND34_SINGER_ARTIST = (
    "美翔", "SILVER GIN-G", "藤沢夕夏",
)
TEAM_TARGET_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND34_SINGER_ARTIST})
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in ROUND34_SINGER_ARTIST})
# 2026-12-30 라운드20 — 22:19 자동싱크 포털 재수집으로 새로 들어온 비아이돌 밴드 Paledusk(FUUKUOKA発 4인조 메탈코어 밴드 · paledusk.com/biography · avex A.S.A.B)가
#  target_type=artist 인데 category=underground 로 남아 'artist 팀 地下 배지 금지' 가드가 실패 → 라운드10(ヤバイTシャツ屋さん 등)과 같은 조치로 category 를 맞춘다.
TEAM_CATEGORY_OVERRIDES[_norm_name("Paledusk")] = "artist"
# 2026-12-29 라운드10 — 자동싱크(604adc0 라인업 절단 확장 반영: 紅白歌合戦·ももいろ歌合戦 라인업 98·124명)로 새로 들어온
#  비아이돌 아티스트가 target_type=artist 인데 category=underground 로 남아 'artist 팀 地下 배지 금지' 가드가 실패
#  → category 를 맞춘다(라운드8 ゴスペラーズ 때와 같은 조치).
#  · ヤバイTシャツ屋さん·King Gnu·キタニタツヤ·かりゆし58·ゆず·稲葉浩志 = artist(가수·밴드)
#  · 森口博子 = character(ANISAMA FUKUOKA 2027 애니송 페스) → category null(FLOW·鈴木このみ 등 다른 애니송 캐릭터 팀과 동일)
TEAM_CATEGORY_OVERRIDES.update({_norm_name(n): "artist" for n in (
    "ヤバイTシャツ屋さん", "King Gnu", "キタニタツヤ", "かりゆし58", "ゆず", "稲葉浩志",
)})
TEAM_CATEGORY_OVERRIDES[_norm_name("森口博子")] = None
# 2026-12-29 라운드9 — 오분류 정리(YOASOBI·HANA·二宮和也).
#  · YOASOBI: 포털(紅白歌合戦 라인업)에서 idol·underground 로 떨어진 음악 듀오 → artist.
#  · HANA: B-RAVE 소속 7인조 걸그룹(ちゃんみな 프로듀스「No No Girls」출신 · 공식 https://hana.b-rave.tokyo/profile/ ·
#    Wikipedia「HANA (ガールズグループ)」· ソニー・ミュージックレーベルズ 보도자료 2026-08-28 「7人組ガールズグループ」).
#    oshi 페스티벌(targetType=artist) 라인업 하나 때문에 artist 로 굳어 있었으므로 idol·major 로 정정.
#  · 二宮和也: 紅白歌合戦 라인업에서 idol·underground 로 떨어졌으나 실제로는 ARASHI 멤버·솔로 가수·배우 — target_type idol 유지,
#    category 만 major 로 정정(강제 artist 강등하지 않는다).
TEAM_TARGET_OVERRIDES[_norm_name("YOASOBI")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("YOASOBI")] = "artist"
TEAM_TARGET_OVERRIDES[_norm_name("HANA")] = "idol"
TEAM_CATEGORY_OVERRIDES[_norm_name("HANA")] = "major"
# 2026-12-30 세나님 지시 #114357 — 二宮和也(ARASHI 해체 후 솔로 가수·배우)는 아이돌이 아니라 artist.
#  「아라시는 이제 해체 해버렸는데」 → target_type·category 모두 artist, 랭킹 제외(excludeFromRanking=true · 프로필·팀 행에 함께 기록).
TEAM_TARGET_OVERRIDES[_norm_name("二宮和也")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("二宮和也")] = "artist"
# 2026-12-31 자동싱크(見放題東京2027 라인업 · targetType=artist 페스)로 target_type 이 artist 가 된 ルサンチマン —
#  록 밴드(見放題東京2027 공식 출연진 https://tokyo.mihoudai.jp/artists/ · ポップス/ロック)이면서 같은 팀이 지하아이돌 포털
#  (大晦日 Nikoん 企画 · 下北沢SHELTER) 라인업에도 있어 category 가 underground 로 남았다 → 정본 규칙(artist 는 underground 불가)대로 artist.
TEAM_TARGET_OVERRIDES[_norm_name("ルサンチマン")] = "artist"
TEAM_CATEGORY_OVERRIDES[_norm_name("ルサンチマン")] = "artist"
# 2026-12-29 유키 #114053 — EBiDAN NEXT(149명)는 STARDUST PROMOTION 소속 研究生(신인·젊은 배우 집단 EBiDAN) → category major 로 정정.
#  2026-12-29 당시에는 미성년자가 섞여 있을 수 있어 팀 단위로 랭킹·홍보 제외했으나,
#  2026-12-30 세나님 지시 #114969·#114992 로 기준 변경: 공식 생년월일 확인 후 중학생 이상 멤버는 해제, 초등학생 멤버 개인에만
#  excludeFromRanking·excludeFromPromotion 을 단다(팀 단위 플래그는 제거). 별칭 행('Not Found'·'by standard')에는 privacyNotice 를 상속한다.
TEAM_CATEGORY_OVERRIDES[_norm_name("EBiDAN NEXT")] = "major"
# 2026-12-30 세나님 지시 #114992 (초등학생 팀·멤버 개인정보 보호):
#   hidePhotosAndMemberX=true 인 팀(초등학생 유닛 天神娘·BABY HEART)은 모달에서 사진(팀·멤버)과 멤버 X 링크를 싣지 않는다.
#   privacyNotice = {"ja": ..., "ko": ...} — 초등학생 멤버가 1명 이상 있는 팀의 모달에 보호 안내 문구로 표시(전체 초등학생 팀 + 혼합 팀 ハロプロ研修生·EBiDAN NEXT).
TEAM_OPTIONAL_FIELDS = ("photo", "bio", "bioJa", "base", "baseKo", "members", "links", "memberProfiles", "aliases", "excludeFromRanking",
                        "excludeFromPromotion", "photoSource", "photoSourceUrl", "subUnits", "hidePhotosAndMemberX", "privacyNotice")

# 2026-12-29 라운드4 — 이벤트 출연 기록이 아직 없어도 팀 DB 에 남기는 프로필 전용 팀(소속사 공식 프로필로 확인).
# 株式会社グラヴィティ 공식 사이트·공식 lit.link(ゆるっと革命団 · 藍色アステリズム · 恋情アークライト).
# 이벤트가 하나도 없으면 build_teams_doc 이 팀 행을 만들지 않아 팀 DB에서 빠지므로, 이 3팀만 eventCount 0 팀 행으로 포함한다.
# 2026-12-29 라운드8 — 랭킹(data/idol_member_followers.json)에는 있는데 idol_teams.json 행이 없어
# 랭킹에서 팀 카드를 누르면 모달이 비어 보이던 64팀(전원 underground·전원 프로필 보유·eventCount 0)도 함께 포함한다.
# (프로필 only 팀 행이 생기면 모달이 이름·사진·멤버·팔로워를 그대로 보여준다.)
ROUND8_PROFILE_ONLY_RANKING_TEAMS = (
    "サークルライチ塾生", "More Sisters", "ふぇありーているず！", "ルチアーズ", "AQA", "あたまのなかは8ビット⁉︎", "Lovely popo", "パピマシェ", "逆転ねこぱんちっ！",
    "ばり♡KAWA!!", "わたあめびーすたーず", "AiliceNoa", "ばたんキュン", "朝練ガールズ", "#フラサービックル", "アオハル✓ me", "ネオハレーション", "めたセン",
    "大きくなれ！ルッコでか三郎", "スキュラ", "夢幻に咲く詩", "福を架ける少女", "リトルーチェ", "ラブリック", "アイビーの咲く頃に", "ルナリウム", "プリンセス物語", "甘いものには毒がある。",
    "HiMEMENT", "めいどinみんな！", "EMOE", "ExciteOneSelf", "DOKUDOKU", "LOVExxBAD", "acro-A", "親不孝Dolls", "みみっchu",
    "SØiD", "あいらしっく", "#BEMYLOVE", "SoRaLis", "SSSG", "スマートオブジェクト", "LΛMBDA", "GreenNote", "プリュネ♡トゥインクレット",
    "I tie to", "Chimo", "已己巳己-いこみき-", "Chit Chat", "Rouciel", "レチェルチェ", "S☆UTHERN CROSS", "哲誠", "にちようびのきしかいせい",
    "ぱぁなしぁ", "Hello ∵ Mallo", "限界RABBIT", "SHiroFraiN", "かいじゅうのうた", "patria parade", "Hi-Fi GIRLs PROJECT",
    "リトルシェノン", "衣笠利世",
)
# 2026-12-29 라운드9 — 신규 프로필 3그룹(공식 사이트·공식 X 확인)은 이벤트 라인업에 그룹명 단독 표기가 아직 없어
# 프로필 전용(idol·eventCount 0) 팀 행으로 포함한다. 멤버 개별 표기 행(○○(SIR) 등)은 별칭 행이 된다.
ROUND9_NEW_PROFILE_TEAMS = ("SIR", "天神娘", "CoCoRo学園")
# 2026-12-29 라운드10 — 유키 b7e97104 보존: 椿あやね(솔로) 프로필은 2026-12-30 秋葉原SinfoniA 공연(LivePocket) 이벤트가
# 자동싱크 갱신에서 빠져 팀 행이 사라졌다 → 프로필 전용 팀 행(eventCount 0)으로 남겨 프로필·멤버·링크 보존.
ROUND10_KEEP_PROFILE_TEAMS = ("椿あやね",)
# 2026-12-30 유키 #114119 랭킹 갱신(6,450→7,002명 · 1,264→1,392팀) — 랭킹에는 있지만 업커밍 공연이 없어 팀 행이 없던
# 20팀을 프로필 전용(idol·eventCount 0) 팀 행으로 포함한다(랭킹에서 팀 카드를 누르면 모달이 비지 않게 — 라운드8 64팀과 같은 폴백).
ROUND12_PROFILE_ONLY_RANKING_TEAMS = (
    "みるせんっ！", "アップアップガールズ（プロレス）", "テディアンドロイド", "さよならステイチューン", "フルーティー♡",
    "MANACLE", "奏音コレクト", "Secret Pinky", "ハウツー世界征服", "i Moon", "pureran story", "KIMIDOKU",
    "戦闘力、たったの3。", "新生★大阪24区ガールズ", "Break the Limit", "超ねこぱーてぃー", "るみのん°",
    "ki.o.ku", "セカイシティ", "JiggyJade",
)
# 2026-12-30 라운드12 — 신규 프로필 high 55팀 중 12/30 자정 롤오버로 12/29 공연이 끝나 팀 행이 빠진 5팀을
# 프로필 전용(idol·eventCount 0) 팀 행으로 포함한다(라운드9 신규 프로필 3그룹·라운드10 椿あやね 과 같은 폴백).
ROUND12_NEW_PROFILE_TEAMS = ("PPPR!!-ピポパロ-", "わたりがに.com", "名称非公開", "森あんぱん", "ミームトーキョー(meme tokyo.)")
PROFILE_ONLY_TEAM_NAMES = (("ゆるっと革命団", "藍色アステリズム", "恋情アークライト")
                           + ROUND8_PROFILE_ONLY_RANKING_TEAMS + ROUND9_NEW_PROFILE_TEAMS
                           + ROUND10_KEEP_PROFILE_TEAMS + ROUND12_PROFILE_ONLY_RANKING_TEAMS
                           + ROUND12_NEW_PROFILE_TEAMS)
# 2026-12-30 라운드13 — 신규 프로필 high 28팀은 전원 공연 일정이 있어 팀 행이 만들어진다(프로필 전용 폴백 불필요 · 빈 튜플).
ROUND13_NEW_PROFILE_TEAMS = ()
PROFILE_ONLY_TEAM_NAMES = (("ゆるっと革命団", "藍色アステリズム", "恋情アークライト")
                           + ROUND8_PROFILE_ONLY_RANKING_TEAMS + ROUND9_NEW_PROFILE_TEAMS
                           + ROUND10_KEEP_PROFILE_TEAMS + ROUND12_PROFILE_ONLY_RANKING_TEAMS
                           + ROUND12_NEW_PROFILE_TEAMS + ROUND13_NEW_PROFILE_TEAMS)
# 2026-12-30 라운드14 — 신규 프로필 high 16팀은 전원 공연 일정이 있어 팀 행이 만들어진다(프로필 전용 폴백 불필요 · 빈 튜플).
ROUND14_NEW_PROFILE_TEAMS = ()
PROFILE_ONLY_TEAM_NAMES = (("ゆるっと革命団", "藍色アステリズム", "恋情アークライト")
                           + ROUND8_PROFILE_ONLY_RANKING_TEAMS + ROUND9_NEW_PROFILE_TEAMS
                           + ROUND10_KEEP_PROFILE_TEAMS + ROUND12_PROFILE_ONLY_RANKING_TEAMS
                           + ROUND12_NEW_PROFILE_TEAMS + ROUND13_NEW_PROFILE_TEAMS + ROUND14_NEW_PROFILE_TEAMS)
# 2026-12-30 라운드20 — 22:19 자동싱크 포털 재수집에서 공연이 빠져 팀 행이 사라진 랭킹 3팀(프로필 보유 · idol·underground)을
#  프로필 전용(eventCount 0) 팀 행으로 포함한다(라운드8 64팀·라운드12 20팀과 같은 폴백 — 랭킹 카드 모달이 비지 않게).
ROUND20_PROFILE_ONLY_RANKING_TEAMS = ("fairy☆elements", "アイドル失格", "ときめき♡えもーしょん")
# 2026-12-30 라운드20 — 天音啓 from とこらび 의 정본 그룹 프로필 永久のLovin'Struck（とこらび） 는 별도 라인업 표기가 아직 없으므로
#  프로필 전용(idol·eventCount 0) 팀 행으로 포함한다(라운드9 SIR·天神娘·CoCoRo学園 과 같은 폴백).
#  → 팀 행에 aliases 가 실려 team-card 가 「天音啓 from とこらび」 모달을 그룹 정본 프로필로 연다.
ROUND20_PROFILE_ONLY_TEAM_NAMES = ("永久のLovin'Struck（とこらび）",)
PROFILE_ONLY_TEAM_NAMES = PROFILE_ONLY_TEAM_NAMES + ROUND20_PROFILE_ONLY_RANKING_TEAMS + ROUND20_PROFILE_ONLY_TEAM_NAMES
# 2026-12-31 라운드26 — 신규 프로필 姫矢ゆず · 千慄レベリオ 는 라인업 행 표기(姫矢ゆず(河合柚花/姫上ゆず) · 千慄リベリオ)와 이름이 달라
#  별칭 행만 생기면 정본 행이 없어 team-card 모달이 비어 보인다 → 프로필 전용(idol·eventCount 0) 정본 팀 행으로 포함한다
#  (라운드20 永久のLovin'Struck（とこらび） 과 같은 폴백 — 팀 행에 aliases 가 실려 별칭 행 모달이 정본 프로필로 열린다).
ROUND26_PROFILE_ONLY_TEAM_NAMES = ("姫矢ゆず", "千慄レベリオ")
PROFILE_ONLY_TEAM_NAMES = PROFILE_ONLY_TEAM_NAMES + ROUND26_PROFILE_ONLY_TEAM_NAMES
# 2026-12-31 자정 롤오버 — 랭킹(data/idol_member_followers.json)에 오른 팀은 업커밍 공연 0건이 돼도(어제 공연이 끝나
# 팀 행이 통째로 빠지면 랭킹 카드 모달이 비고 랭킹↔팀 DB 매칭이 깨진다) 프로필이 있으면 팀 행(eventCount 0)을 유지한다.
# 날짜에 묶인 고정 목록(ROUND8/12/20) 대신 랭킹 파일에서 매 실행마다 동적으로 뽑아 내일 자정 롤오버에도 스스로 복구된다.
# (프로필이 없는 랭킹 팀은 build_teams_doc 의 profiles.get(ponly) 검사에서 걸러져 행이 생기지 않는다.)
MEMBER_FOLLOWERS_PATH = os.path.join(BASE, "data", "idol_member_followers.json")


def _ranking_profile_only_keys() -> frozenset:
    try:
        doc = load_json(MEMBER_FOLLOWERS_PATH)
    except Exception:  # noqa: BLE001 - 랭킹 파일이 없으면 정적 목록만 쓴다
        return frozenset()
    keys = set()
    for row in (doc.get("teams") or []):
        if not isinstance(row, dict):
            continue
        name = row.get("name") or row.get("teamKey")
        if not name or row.get("excludeFromRanking") is True:
            continue
        key = _norm_name(str(name))
        if key:
            keys.add(key)
    return frozenset(keys)


PROFILE_ONLY_TEAM_KEYS = frozenset(_norm_name(n) for n in PROFILE_ONLY_TEAM_NAMES) | _ranking_profile_only_keys()


def _canonical_team_keep_keys(profiles=None) -> frozenset:
    """이벤트가 롤오버돼도 팀 DB 에 남겨야 할 '정본 팀' 키.

    - 프로필(data/idol_team_profiles.json)이 있는 팀
    - 분류 오버라이드(TEAM_TARGET_OVERRIDES·TEAM_CATEGORY_OVERRIDES)에 이름이 오른 팀
    - 수동 별칭(TEAM_ALIASES) 중 정본 프로필이 있는 팀(별칭 행 유지)
    - 랭킹 팀 중 프로필이 있는 팀 · 고정 프로필 전용 목록(PROFILE_ONLY_TEAM_KEYS)
    공연 종료·출처 갱신으로 이벤트에서 빠져도, 이미 팀 DB 에 있던 정본 팀은
    build_teams_doc 의 prev_teams 캐리오버로 eventCount 0 행을 유지한다(진짜 단발 공연 팀은 빠진다).
    """
    profs = profiles or {}
    keys = set(profs)
    keys |= set(TEAM_TARGET_OVERRIDES) | set(TEAM_CATEGORY_OVERRIDES)
    for alias, canon in TEAM_ALIASES.items():
        if _norm_name(canon) in profs:
            keys.add(_norm_name(alias))
    keys |= (PROFILE_ONLY_TEAM_KEYS & set(profs))
    return frozenset(k for k in keys if k)


# 추가출연자 안내문('andmore' / 'and more!!' / '…')이 출연진 칸에 섞여 팀명으로 들어온 것 (2026-12-27, T-363).
# - 'andmore'·'and more!!' 만 있는 항목은 팀이 아니므로 빈 문자열로.
# - 'Calls Name Again andmore!!'→'Calls Name Again', 'シンガーズハイ and more…'→'シンガーズハイ',
#   'SKILL of light andmore!!'→'SKILL of light' 처럼 뒤에 붙은 안내문만 뗀다.
#   ('ODMR andmore!! 【DJ】Shige-Bitch' 처럼 뒤에 다른 출연·괄호가 더 붙은 복합 표기는 건드리지 않는다.)
_ANDMORE_ONLY_RE = re.compile(r"^(?:and\s*more|andmore)\s*(?:!!|!|…|\.\.\.)?$", re.I)
_ANDMORE_SUFFIX_RE = re.compile(r"[\s　]+(?:and\s*more|andmore)\s*(?:!!|!|…|\.\.\.)?\s*$", re.I)


def _clean_andmore_name(name: str) -> str:
    """출연진 칸의 'andmore' / 'and more!!' / '…' 추가출연자 안내문만 정리한 이름."""
    s = str(name or "").strip()
    if not s:
        return s
    if _ANDMORE_ONLY_RE.match(s):
        return ""
    return _ANDMORE_SUFFIX_RE.sub("", s).strip()


# 2026-12-28 세나님 캡처(IMG_5489) — 출연진 칸의 주석 괄호: '柊優花（声のみ）'처럼 역할·출연 형태를 괄호로 덧붙인 표기.
# 팀 이름이 아니므로 괄호 주석만 떼고 팀명('柊優花')으로 정리한다. 실제 팀명의 괄호 표기
# ('Appare!(天晴れ！原宿)' · 'アブソプ(Absopetus)' 같은 별칭·구분 표기)는 건드리지 않는다.
_CAST_NOTE_PAREN_RE = re.compile(r"[（(]\s*(?:声のみ|声だけ|声の出演|音声のみ|VTR(?:出演)?|写真のみ|映像のみ)\s*[)）]\s*$")


def _strip_cast_note(name: str) -> str:
    """출연진 이름 끝의 주석 괄호('（声のみ）' 등)만 뗀 이름."""
    return _CAST_NOTE_PAREN_RE.sub("", str(name or "")).strip()


# 2026-12-28 아카네 전수 QA '확인 필요' 팀 49건 확정 — 출연 형태 주석만 붙은 표기를 실제 이름으로 정리한다.
# '(O.A)' = 오프닝 액트, '(BAND SET)' = 밴드 세트 연주. 같은 공연에 맨이름 표기가 따로 있는 팀은
# (大石裕太郎) 그 맨이름 팀으로 합쳐진다. 다른 팀의 '(BAND SET)' 표기(妖狐繚乱 등)는 이미 aliasOf 로
# 연결돼 있으므로 여기 넣지 않는다(이름을 바꾸면 별칭 연결이 끊긴다).
# 2026-12-29 라운드8 — '=LOVE' 팀 행 표시명 정리. 이벤트 라인업에 'LO×VE'(포털)와 '=LOVE'(H1 큐레이션)가 섞여
# 있는데 포털 표기가 먼저 읽혀 팀 행 이름이 'LO×VE' 로 굳어 있었다. _norm_name 은 둘 다 'love' 라 랭킹 teamKey 'love'·
# 멤버 별칭·프로필(=LOVE) 매칭은 그대로 두고, 팀 행 이름만 공식 표기 '=LOVE' 로 고정한다.
TEAM_DISPLAY_NAME_OVERRIDES = {_norm_name("LO×VE"): "=LOVE"}
# 2027-01-03 P2 — ꒰ঌ Lily's Doll ໒꒱ 표시명 정리. 이벤트 라인업의 장식 표기 '꒰ঌ Lily's Doll ໒꒱' 가 팀 행 이름으로 굳어 있었다.
# _norm_name 은 둘 다 'lilysdoll' 이라 팀 키·멤버·랭킹은 그대로. 공식 표기 'Lily's Doll' 로 팀 행 이름만 고정한다(공식 X @lilysdoll).
# 'Lily's Dolls' 는 이미 별칭 행(aliasOf Lily's Doll).
TEAM_DISPLAY_NAME_OVERRIDES[_norm_name("Lily's Doll")] = "Lily's Doll"
TEAM_NAME_NOTE_FIXES = {
    "Goo Goo Goo (O.A)": "Goo Goo Goo",
    "あま神まりあ(BAND SET)": "あま神まりあ",
    "ハヤシケイ(BAND SET)": "ハヤシケイ",
    "三島想平(BAND SET)": "三島想平",
    "大石裕太郎(BAND SET)": "大石裕太郎",
}
# 2026-12-30 라운드15 — '/' 에서 갈라진 출연진 조각 복원과 공식 표기 정리.
#  · ug → ug/y : idolgenba('IN THE MIDDLE' · 'Short Scale') · 大塚Hearts Next('GOO!') 원문 표기 'ug/y' 가 '/' 에서 갈렸다.
#    기존 ug/y 팀(프로필 보유 · 4공연)으로 합쳐지고, 라운드5에서 artist 로 오분류된 ug 팀 행은 사라진다.
#  · Jewel · JeweL → B/Jewel : LivePocket 'B/Jewel'(Pr!nce FES～新春SP～) · 'B/JeweL'(20祭 ~I Need U~) 원문 표기.
#    'B' 조각은 QA 정리로 이미 빠졌고 남은 'Jewel'·'JeweL'(대소문자 차이 · _norm_name 은 같은 키)을 둘 다 'B/Jewel' 로 모은다.
#  · MERRY BAD END(メリーバッドエンド) → ふたりはメリーバッドエンド : 第10回ももいろ歌合戦 공식 명단 표기.
TEAM_NAME_NOTE_FIXES.update({
    "ug": "ug/y",
    "Jewel": "B/Jewel",
    "JeweL": "B/Jewel",
    "MERRY BAD END(メリーバッドエンド)": "ふたりはメリーバッドエンド",
})
# 2026-12-31 아이미 QA 파트 B(남은 P1) — 출연 형태 접두어는 팀명이 아니다.
#  · 'オープニングアクト：BLUE DAYS CLUB' → 정규 팀명 'BLUE DAYS CLUB'(8인 팀 · 라운드8 별칭 승격분과 같은 정본).
#  · 접두사(オープニングアクト：/O.A.：)는 _OPENING_ACT_PREFIX_RE 가 떼고, 정확 일치는 TEAM_NAME_NOTE_FIXES 로도 고정한다.
TEAM_NAME_NOTE_FIXES.update({
    "オープニングアクト：BLUE DAYS CLUB": "BLUE DAYS CLUB",
})
# 'オープニングアクト：XXX' · 'オープニングアクト: XXX' · 'O.A.：XXX' 같은 역할 접두어를 떼고 팀명만 남긴다(범용 규칙).
_OPENING_ACT_PREFIX_RE = re.compile(r"^(?:オープニングアクト|オープニング・アクト|O\.?A\.?)\s*[：:]\s*")
# 2026-12-31 라운드28 — 같은 이름 동명이인 분리(이벤트 단위 안전 처리).
#  · ECLAT Vol.2(世界館 2027-02-06 · ticketdive.com/event/eclat2) 라인업 'Ayaka' 는 댄스 쇼케이스 출연자
#    (TicketDive 공식 상세 「このステージに立つのは、それぞれが“主役”として輝くダンサーたち。」 · 라인업 102명 전원 artist)로,
#    2027-01-17 アイ♥ゲキ 라인업 'AYAKA'(haneul 아야카 · 공식 X @Ayakaclover888)와 동일인이라는 근거가 없다.
#    → 이 이벤트에서만 표기를 'Ayaka（ECLAT）' 로 분리하고 artist 로 둔다(프로필 AYAKA 와 연결되지 않게).
#  · 매칭은 이벤트 id 와 상세 URL 로만 한다 — 다른 이벤트의 'Ayaka' 표기는 건드리지 않는다.
LINEUP_NAME_FIX_BY_EVENT = {
    "portal-tick-398be75ab6": {"Ayaka": "Ayaka（ECLAT）"},
    "ticketdive.com/event/eclat2": {"Ayaka": "Ayaka（ECLAT）"},
}


def _lineup_event_name_fixes(ev):
    """이벤트 단위 출연진 표기 분리 규칙(라운드28). 매칭 없으면 빈 dict."""
    if not isinstance(ev, dict):
        return {}
    fixes = LINEUP_NAME_FIX_BY_EVENT.get(str(ev.get("id") or "").strip())
    if fixes:
        return fixes
    url = str(ev.get("detailUrl") or "").strip().lower().rstrip("/")
    for key, val in LINEUP_NAME_FIX_BY_EVENT.items():
        if "/" in key and key in url:
            return val
    return {}


def apply_lineup_event_name_fixes(ev) -> int:
    """이벤트 단위 출연진 표기 분리(라운드28)를 ev 에 적용하고 바꾼 lineup 칸 수를 돌려준다."""
    fixes = _lineup_event_name_fixes(ev)
    if not fixes:
        return 0
    n = 0
    for _key in ("lineup", "lineupJa"):
        _lu = ev.get(_key)
        if isinstance(_lu, list) and _lu:
            _new = [fixes.get(str(x).strip(), x) for x in _lu]
            if _new != _lu:
                ev[_key] = _new
                n += 1
    return n


def _team_clean(name: str) -> str:
    s = re.sub(r"^【[^】]*】[：:]?\s*", "", str(name or "")).strip()
    s = _OPENING_ACT_PREFIX_RE.sub("", s).strip()
    s = _clean_andmore_name(_strip_cast_note(s))
    return TEAM_NAME_NOTE_FIXES.get(s, s)


# 플레이스홀더성 팀명 (2026-12-27) — 라이브하우스·포털 출연진 칸에 '詳細画像をご確認下さい。'·
# 'coming soon...'·'wTBA' 처럼 팀 이름이 아닌 안내문·빈칸이 섞여 팀 DB(idol_teams.json)와
# 공연 카드 '출연' 칩에 들어온다.
# 공연 자체는 실제 공연일 수 있으므로 이벤트는 빼지 않고 팀 DB·출연진(lineup)에서만 뺀다.
# 'タイトル未定'(실제 아이돌 그룹)·'ワガママきいて??'·'ya!ya?'·'マシンガンエチケット' 같은 실제 팀명은 걸리지 않게 좁게 본다.
_PLACEHOLDER_MESSAGE_RE = re.compile(
    r"詳細.{0,6}ご確認(?:下さい|ください)?[。.！!]*|"          # 詳細画像をご確認下さい。 / 詳細欄をご確認下さい
    r"詳細画像(?:を(?:ご)?(?:確認|参照))?[。.！!]*|"
    r"ご確認(?:下さい|ください)[。.！!]*|"
    r"詳細未定[。.！!]*|"
    r"(?:後日発表|随時更新)[。.！!]*|"                        # 出演者後日発表 / 随時更新
    r"(?:画像|フライヤー|チラシ|ビラ|タイムテーブル|タイムスケジュール)(?:を|で)?(?:ご)?(?:参照|確認)(?:下さい|ください)?[。.！!]*|"
    r"(?:com+ing|comig)\s*soon[!！.。]*|"                  # coming soon... / comig soon!!
    r"\bw?(?:TBA|TBD|TBC)\b",                              # wTBA / TBA / TBD / TBC
    re.I)
_PLACEHOLDER_TEAM_RE = re.compile(
    _PLACEHOLDER_MESSAGE_RE.pattern + r"|" +
    r"^衣装\s*[：:]|"                                      # '衣装：羊コーデ' 같은 의상 안내 메타 행(2026-12-31)
    r"^[^\w]{1,5}$|"                                        # '…' / '???' / '????' 같은 기호만
    r"^.{1,2}…$",                                          # 'a…' 같은 말줄임
    re.I)
# 2026-12-28 아카네 전수 QA(akane_qa_20261228.csv) 확정 — 팀 DB 에 넣지 않는 비(非)팀 표기 43개.
# 기호만 있는 이름(《DJ》→_norm_name 'dj' 등)은 정규화 비교가 위험해 원문 정확 일치로만 본다.
NON_TEAM_NAME_EXACT = frozenset({
    # (1) 페스티벌·행사 브랜드명이 그대로 팀으로 등록된 15개 — 행사(이벤트) 자체는 유지한다.
    "ANISAMA FUKUOKA 2027", "ARABAKI ROCK FEST.27", "COMING KOBE27", "COUNTDOWN＋Alpha 2026→2027",
    "DEAD POP FESTiVAL 2027", "GMO SONIC 2027", "GO OUT JAMBOREE 2027", "KOBE MELLOW CRUISE 2027",
    "LISANI! TOKYO 2027", "MEGA VEGAS 2027", "SAKAE SP-RING 2027", "STARCORE MUSIC 年末感謝祭",
    "SYNCHRONICITY'27", "VIVA LA ROCK 2027", "docomo presents THE MUSIC STADIUM 2027",
    # (2) 출연진 칸의 플레이스홀더(기타/없음/추후 출연/행사 유형 표기) 10개.
    "その他", "and more...?", "《DJ》", "《客演》", "なし", "シークレットゲスト",
    "ワンマンライブ", "主催ライブ", "他", "定期ライブ",
    # (3) 출연진 역할·주석·복합 표기 18개 — 밴드 멤버 역할 약어·주최자 메모 등 팀 이름이 아니다.
    "B. 和佐田達彦 / Ds. ファンキー末吉", "Ba. 永田雄樹 (JABBERLOOP / POLYPLUS)", "Ba.IKUO",
    "Cl. Akane", "Cl. 辻本美博 (POLYPLUS / Calmera)", "DJ shotac",
    "Dr. 横田誓哉 (chang Project)", "Gt. 橋本孝太", "Gt.Kenshiro", "MC Kai",
    "O.A. ミズキ弾き語り(仮)", "Shom [DJ] Kimists(THE GAME SHOP", "UNVEIL【DJ】Kimists(THE GAME SHOP)",
    "Vo. 二井原実 / G. 橘高文彦", "dj: PMcK/bodymovers", "ビンゴ大会 (やすだ司会)",
    "枕芸者しと ワンマンライブ", "柊優花（声のみ）",
    # 2026-12-28 아카네 전수 QA '확인 필요' 확정 — MERRY POP 은 공연 기획명(출연: GRINOAH · Lumi Prima 외)이라
    # 팀이 아니다. 공연 이벤트 자체와 출연진(lineup: SPRISE·アブソプ·GRINOAH 등)은 그대로 둔다.
    "MERRY POP (GRINOAH · Lumi Prima 외)",
})
# 2026-12-30 라운드12 스캔 — 라운드11 junk 14건 재검증에서 안전 제거 12건(이벤트명·회장명·크레딧·안내문 혼입).
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 실제 아이돌 공연이라 유지한다.
#  · 名称非公開 는 실제 익명 아이돌 그룹(idolwatch 1371 · X @MEISHOHIKOKAI)으로 확인돼 신규 프로필로 편입(이 목록 제외).
#  · メンバー募集卍(バカは死ぬまでなおらない。) 는 idolwatch 동명 그룹 존재로 보류 — 이 목록에 넣지 않는다.
ROUND12_NON_TEAM_JUNK = frozenset({
    "ブラジル料理",
    "2会場サーキット",
    "SHIBUYA THE GAME & Star Lounge",
    "sugarland (AIWO · Axelight · AZ-ON 외)",
    "一般入場不可",
    "企画",
    "MC 鈴野なご実",
    "ウォーリー木下（演出）",
    "叶望立夏 주최",
    "超！Lovely 年末SP",
    "その他新人モデルも出演予定",
    "下北沢シャングリラ",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND12_NON_TEAM_JUNK
# 2026-12-30 라운드13 스캔 — 정크 안전 제거 9건(이벤트명 조각·회장명 혼입·라인업 표기 절단 조각).
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다.
#  · 特撮) = '大槻ケンヂ(筋肉少女帯、特撮)' 라인업 표기가 괄호 중간에서 잘려 생긴 조각(같은 인물 → 大槻ケンヂ(筋肉少女帯 행이 정본).
#  · あけおめ、今年も頑張るぞSP Day2 · ～出会いの記念日～ · BUNFES · Alice in, Xmas Wonderland · Kick ass GIG · REBEL REBEL 【NIGHT】：AIMIA = 이벤트명 조각.
#  · AMASTAGEなんば店 · AMASATGE = 회장명(AMASTAGE なんば店 / 오타) 혼입.
#  · メンバー募集卍(バカは死ぬまでなおらない。) 는 보류 유지 — 이 목록에 넣지 않는다.
ROUND13_NON_TEAM_JUNK = frozenset({
    "特撮)",
    "あけおめ、今年も頑張るぞSP Day2",
    "～出会いの記念日～",
    "BUNFES",
    "Alice in, Xmas Wonderland",
    "Kick ass GIG",
    "REBEL REBEL 【NIGHT】：AIMIA",
    "AMASTAGEなんば店",
    "AMASATGE",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND13_NON_TEAM_JUNK
# 2026-12-30 라운드14 스캔 — 정크 안전 제거 1건(라인업 표기 두 팀이 공백 없이 붙어 한 행으로 파싱된 조각).
#  · Drawry.ENDER YEAHHHz = 'Drawry.' + 'ENDER YEAHHHz' — 두 팀 모두 프로필 보유·커버 완료 상태.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다. メンバー募集卍(…) 는 보류 유지(이 목록에 넣지 않는다).
ROUND14_NON_TEAM_JUNK = frozenset({
    "Drawry.ENDER YEAHHHz",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND14_NON_TEAM_JUNK
# 2026-12-30 QA 정리 — 정크 안전 제거 4건(출연진 표기 플레이스홀더 · '/' 분리 조각).
#  · etc... = 출연진 자체가 'etc...' 인 플레이스홀더(LivePocket 'Heyhe1 / KANTA / etc...', iCOLONY iDOL LiVE 132).
#  · B = LivePocket 'B/Jewel'(Pr!nce FES～新春SP～) · 'B/JeweL'(20祭 ~I Need U~) 이 '/' 에서 갈려 생긴 조각 — 원 표기는 'B/Jewel'.
#  · S = Zirco Tokyo 'S/HE'(Darco vol.25) 가 '/' 에서 갈려 생긴 조각 — 원 표기는 'S/HE'.
#  · y = idolgenba 'ug/y'(IN THE MIDDLE · "Short Scale") 가 '/' 에서 갈려 생긴 조각 — 원 표기는 'ug/y'.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다.
ROUND15_NON_TEAM_JUNK = frozenset({
    "etc...",
    "B",
    "S",
    "y",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND15_NON_TEAM_JUNK
# 2026-12-30 라운드16 스캔 — 정크 안전 제거 1건(컴필레이션 시리즈명이 공연 제목에서 출연자로 잘못 분리됨).
#  · wish me luck: 타워레코드 시부야 공식 페이지(2027-01-09 iroha pre.「wish me luck4」release live！☆)의 실제 출연은
#    akebono / マキノアンジュ / ランドラーク / IMASHI / Pualala / シノカ / NiCK. 'wish me luck' 은 THISTIME RECORDS
#    컴필레이션 시리즈명('wish me luck4' · 수록 20밴드, '白い犬/wish me luck' 은 곡명)일 뿐 출연자가 아니다.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체(portal-towe-2ebed45683)는 유지한다.
#  콜라보·기획 명의 토큰 7건(hold: うたた寝シスギタ byりかち・あんず 외)은 보류 유지 — 이 목록에 넣지 않는다.
ROUND16_NON_TEAM_JUNK = frozenset({
    "wish me luck",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND16_NON_TEAM_JUNK
# 2026-12-30 라운드20 스캔 — 정크 safeRemove 1건(서킷 공연장명이 출연진으로 오분리).
#  · MOSAiC = 下北沢シャングリラ 서킷 공연장명(下北沢シャングリラ·MOSAiC·ERA·WAVER). 이벤트 auto-shangrila-9941
#    (『 IDOL “NEW YEAR” FEVER EVER』 2027-01-03 下北沢シャングリラ)의 lineup 이 공연장 목록으로 잘못 파싱된 행.
#    ERA·WAVER 는 이미 artist 로 분리돼 있고 MOSAiC 만 idol 빈 행으로 남았다. 실제 출연진은 TicketDive(idolnewyearfeverever)에 별도.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 실제 아이돌 공연이라 유지한다.
ROUND20_NON_TEAM_JUNK = frozenset({
    "MOSAiC",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND20_NON_TEAM_JUNK
# 2026-12-30 라운드21 스캔 — 정크 safeRemove 2건(LivePocket 출연자 표기 "/" 분리 파편).
#  · 1 · 2Diary = LivePocket 『月乃りりか卒業公演～Dear Memories 月が綺麗な夜に～』(白金高輪SELENE b2 2027-01-22 · livepocket.jp/e/ree1e)
#    출연자 표기 "SAI²Rium / 1/2Diary" 가 "/" 에서 갈려 생긴 파편 2행. 실제 그룹은 1/2Diary(ニブンノイチダイアリー, 2023-07~2024-01 · 멤버 月乃りりか · ja.wikipedia).
#    해산 그룹이라 정본 신설은 보류(이번 라운드에서는 파편 행 삭제만).
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다.
ROUND21_NON_TEAM_JUNK = frozenset({
    "1",
    "2Diary",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND21_NON_TEAM_JUNK
# 2026-12-31 라운드22 스캔 — 정크 safeRemove 1건(LIQUIDTIME CRUISING 출연자 표기 "/" 분리 파편).
#  · P.C.E) = BEYOND 『LIQUIDTIME MOVEMENT × URBAN CRUISE pre.【LIQUIDTIME CRUISING】』(アメリカ村 BEYOND 2027-01-15 · beyond-osaka.jp/schedule/detail/58618)
#    출연자 표기 「[DJ] Kimists(THE GAME SHOP/P.C.E)」 가 "/" 에서 갈려 생긴 괄호 파편 행. 정본은 DJ Kimists(THE GAME SHOP) 1인이며 같은 이벤트의 K-106 등 8개 이름은 비아이돌 high(클럽/DJ)로 분류.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다.
ROUND22_NON_TEAM_JUNK = frozenset({
    "P.C.E)",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND22_NON_TEAM_JUNK
# 2026-12-31 라운드23 스캔 — 정크 safeRemove 1건(출연자 표기 두 팀을 "/" 로 붙인 혼합 행).
#  · KRD8 /matatabi = 『ESAKA MUSE×新章 大阪☆春夏秋冬『BAND×IDOL -FUSION- 』 HOLIDAY SPECIAL EDITION』(ESAKA MUSE 2027-01-11 · idolgenba.com/events/ca061878-bc78-45b0-b7e9-4f3707fcc1a3)
#    출연표기 「KRD8 /matatabi」. KRD8(大阪·8인)·matatabi(大阪·4인·2026-06 데뷔) 는 각각 프로필 있는 별도 팀이라 혼합 행만 뺀다.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다.
ROUND23_NON_TEAM_JUNK = frozenset({
    "KRD8 /matatabi",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND23_NON_TEAM_JUNK
# 2026-12-31 아이미 QA 파트 B(남은 P1) — 메타 행·비아이돌 혼입 3건. 팀 DB·프로필·출연진 칩에서 뺀다(공연 이벤트 자체는 유지).
#  · 衣装：羊コーデ = LivePocket 『ミニスカポリス『羊コーデでめぇ〜いっぱい楽しもう公演🐑』』(12/28 ソフマップAKIBA) 체키 의상 안내
#    '衣装：来年の干支 羊コーデ' 가 '/' 분리로 출연진 칸에 들어온 조각 — 팀명이 아니다(같은 공연 정규 출연은 ミニスカポリス).
#  · 東京アイドル劇場（アイゲキ） = 高田馬場BSホール 등에서 열리는 아이♥ゲキ 이벤트 시리즈 브랜드명(TicketDive artist 목록에 이벤트명이 들어옴) — 아이돌 팀이 아니다.
#  · お目当て無し = TicketDive 예매 옵션('お目当て' 지정 없음) 문구 — 팀명이 아니다(SUGAR☆VEGA.com × SWEET ERROR 2MAN).
ROUND24_NON_TEAM_JUNK = frozenset({
    "衣装：羊コーデ",
    "東京アイドル劇場（アイゲキ）",
    "東京アイドル劇場(アイゲキ)",
    "お目当て無し",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND24_NON_TEAM_JUNK
# 2026-12-31 라운드24 스캔 — 정크 safeRemove 2건(출연 슬롯 자리표시자·「ゲスト：」 메타 행).
#  · ハイプラ AUDITION ACT = Hype Like it! 공식 사이트의 登壇 슬롯 자리표시자(실제 출연자는 caico（ハイプラ AUDITION ACT）·Still Crying（ハイプラ AUDITION ACT）로 표기) — 팀 이름이 아니다.
#  · ゲスト：望まひろ・ネムレス・SUPERSTARJULIE = LILY&YOU〜まひろちゃんを囲む会〜(WAXX 2027-01-09) 라인업의 「ゲスト：」 접두 + 여러 게스트를 「・」로 묶은 메타 행.
#  팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지한다.
ROUND24SCAN_NON_TEAM_JUNK = frozenset({
    "ハイプラ AUDITION ACT",
    "ゲスト：望まひろ・ネムレス・SUPERSTARJULIE",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND24SCAN_NON_TEAM_JUNK
# 2026-12-31 라운드27 스캔 — 정크 safeRemove 19건 (돌파안 A · 팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지).
#  · ASH = 2027-02-12 ちゅらまちゅりサーキット eventernote 라인업에서 'LilyS/ash' 가 분할돼 생긴 파생 행(actor 16644). 공식 라인업 4곳 어디에도 'ASH' 단독 액트 없음 · 정본 프로필 LilyS/ash 존재.
#  · 콜라보·듀오·합성 명의 14건 (단독 팀이 아닌 '이름+이름' 이벤트 한정 명의):
#     YUTO&KENTO&RYUSEI · Fuuma＋Sho-ta · Shin&Minato · YURÉX(一ノ瀬ゆな+るあん) · haneul (Ayaka＋みれい) · うたた寝シスギタ byりかち・あんず ·
#     じなんぼ～いずシギハラ · みれい+早乙女ゆめ · めゆ×とわねこコラボステージ · れんてつwithわがなま · 中島桃花+月咲らん · 山之内りら+七海まりな ·
#     月咲らん+Loveli · 白鳥さき(CoCoRo学園)+Loveli.
#  · 단독 팀 여부·공식 SNS 불명확 4건: Lumino゜(超FREE BOMBER) · こなん(TOKYO PINK 2027代表会議) · ぬる(なんちゃらフェス) · 校庭カメラギャルゼロ(フュンフ 취소 → ピンチヒッター 校庭カメラギャルツヴァイ).
#  · 19건 전원 blank idol 행(eventCount 1~2 · 프로필 없음 · 랭킹 팀/멤버명 겹침 0). 세나님 승인 '라운드27 돌파안 A'(97.0% 돌파).
#  · ★ 초등학생/키즈 보호 3건(MADAMADA · YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会))은 이 목록에 넣지 않는다 — hold 유지(프로필 0 · 빈 팀 행 그대로).
ROUND27_NON_TEAM_JUNK = frozenset({
    "ASH",
    "YUTO&KENTO&RYUSEI",
    "Fuuma＋Sho-ta",
    "Lumino゜",
    "Shin&Minato",
    "YURÉX(一ノ瀬ゆな+るあん)",
    "haneul (Ayaka＋みれい)",
    "うたた寝シスギタ byりかち・あんず",
    "こなん",
    "じなんぼ～いずシギハラ",
    "ぬる",
    "みれい+早乙女ゆめ",
    "めゆ×とわねこコラボステージ",
    "れんてつwithわがなま",
    "中島桃花+月咲らん",
    "山之内りら+七海まりな",
    "月咲らん+Loveli",
    "校庭カメラギャルゼロ",
    "白鳥さき(CoCoRo学園)+Loveli",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND27_NON_TEAM_JUNK
# 2026-12-31 라운드28 스캔 — 정크 safeRemove 3건 (팀 DB·출연진(lineup) 칩에서만 뺀다 — 공연 이벤트 자체는 유지).
#  · A-ONEs = A1FIRST開発Inc. 의 이벤트·합동 명의(단독 팀 아님). 공식 X @A1FIRSTKAIHATSU 200 'A-ONEsで年越しライブ決定' · 공식 TALENT 페이지에는 メルクマールメルマール·PUREMORPH 2팀만 · 티켓 'A-ONEs集合写メ' = 2팀 합동.
#  · Bstar = AV 매니지먼트 회사 Bstar(출연자 아닌 판매원·소속사명). LivePocket 1/23·1/24 安達夕莉 이벤트 販売元 Bstar · 공식 X @bstar_pro 200 'AVアダルト系マネージメント会社【Bstar】'.
#  · ビースター = Bstar 의 일본어 읽기(같은 회사명 중복 표기). 1/23·1/24 라인업 'Bstar / ビースター / 安達夕莉' 병기.
#  · 3건 전원 blank idol 행(프로필 없음 · 랭킹 팀/멤버명 겹침 0 · eventCount 1).
#  · ★ 초등학생/키즈 보호 3건(MADAMADA · YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会))은 이 목록에 넣지 않는다 — hold 유지.
ROUND28_NON_TEAM_JUNK = frozenset({
    "A-ONEs",
    "Bstar",
    "ビースター",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND28_NON_TEAM_JUNK
# 2026-12-31 잔여 QA — 大塚Hearts Next 1/24 라인업 표기 'ふぃるすふれっと (オリジナル ソロ / ユニット)' 가 괄호 안 '/' 에서
#  갈려 생긴 정크 조각 2행(ユニット) · ふぃるすふれっと (オリジナル ソロ). 파서(_split_lineup_slashes)도 고쳤지만
#  기존 스냅샷·다른 경로로 들어온 조각이 팀 DB 에 남지 않게 정확 일치로 막는다.
ROUND29_NON_TEAM_JUNK = frozenset({
    "ユニット)",
    "ふぃるすふれっと (オリジナル ソロ",
    # 2026-12-31 자동싱크(20:39) 신규 — SHIBUYA DESEO 1/9 라인업의 'antares-夢乃みゆ生誕ステージ-' 는
    #  기존 팀 antares 의 生誕ステージ 企划 표기(팀명 아님) → 팀 행 제거.
    "antares-夢乃みゆ生誕ステージ-",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND29_NON_TEAM_JUNK
# 2027-01-01 도쿄 후속 정리 — ワロップ放送局 2027-01-11 「芸人響の宣伝しまSHOWROOM＆Wallop放送局１月」(TIGET https://tiget.net/events/550687) 출연 칸의
#  역할·순위 플레이스홀더 2개를 팀 DB·출연진(lineup) 칩에서 뺀다(공연 이벤트 자체는 유지).
#  · 女性ＭＣ = 여성 MC(사회자) 역할 표기 · ＳＨＯＷＲＯＯＭイベント上位 = SHOWROOM 이벤트 상위권(플랫폼 순위) 표기 — 팀 실체 아님.
ROUND33_NON_TEAM_JUNK = frozenset({
    "女性ＭＣ",
    "ＳＨＯＷＲＯＯＭイベント上位",
})
NON_TEAM_NAME_EXACT = NON_TEAM_NAME_EXACT | ROUND33_NON_TEAM_JUNK

# 2026-12-28 세나님 합의 — 9時間1500円(공식 X 동결 · 오너 체포 보도 뒤 「그럼 굳이 안해도 될듯 한데」) → 수집 제외 확정.
# 팀 DB·프로필·공연(단독공연 포함) 어디에도 싣지 않는다. 라이브하우스·포털 어느 경로로 들어와도 막는 재발 방지 가드.
EXCLUDED_TEAM_NAMES = frozenset({"9時間1500円"})
_EXCLUDED_TEAM_KEYS = frozenset(_norm_name(n) for n in EXCLUDED_TEAM_NAMES)


def is_excluded_team_name(name: str) -> bool:
    """수집 제외 팀(9時間1500円) 이름이면 True."""
    s = str(name or "").strip()
    return bool(s) and (s in EXCLUDED_TEAM_NAMES or _norm_name(s) in _EXCLUDED_TEAM_KEYS)


def is_excluded_team_only_event(ev: dict) -> bool:
    """출연진이 전부 수집 제외 팀인 공연이면 True (그 팀의 단독공연)."""
    if not isinstance(ev, dict):
        return False
    lineup = [str(x).strip() for x in (ev.get("lineup") or []) if str(x).strip()]
    return bool(lineup) and all(is_excluded_team_name(x) for x in lineup)


def drop_excluded_team_events(events: list):
    """수집 제외 팀의 단독공연은 빼고, 섞인 공연의 출연진·검색어에서는 그 이름만 뺀다 → (남긴 목록, 뺀 공연 수, 출연진에서 뺀 수)."""
    kept, dropped, unlined = [], 0, 0
    for ev in events or []:
        if is_excluded_team_only_event(ev):
            dropped += 1
            continue
        if not isinstance(ev, dict):
            kept.append(ev)
            continue
        for key in ("lineup", "lineupJa"):
            lu = ev.get(key)
            if isinstance(lu, list) and lu:
                new_lu = [x for x in lu if not is_excluded_team_name(str(x))]
                if len(new_lu) != len(lu):
                    ev[key] = new_lu
                    unlined += 1
        kept.append(ev)
    return kept, dropped, unlined


# 2027-01-01 새해 4시간 QC/QA P0 — 초등학생/키즈 보호 3팀(프로필 0 · hold)의 이름을 화면·검색·번역 사전에서 뺀다.
#  · export_missing_profiles.HOLD_KIDS_TEAM_NAMES 와 같은 3팀: MADAMADA · YJC妹組(YJCダンススタジオ) · 奈代るな(TNG撮影会)
#  · 프로필은 만들지 않는다(hold 그대로 · 별도 프로필 생성 금지). 팀 DB(build_teams_doc)가 공연 출연진에서 이 이름을 보고
#    빈 hold 행을 만든 *뒤*, 공개 산출물(카드 출연 칩 · data-search · card index 번역 사전)을 만들기 전에 이름만 뺀다.
#  · 아이♥게키 같은 합동 공연의 출연진·제목 문자열에 섞여 들어온 표기(대소문자·전각괄호 변형 포함)를 모두 지운다.
#  · team DB 의 빈 hold 행은 그대로 둔다(missing_profiles hold_kids 표시 유지).
PROTECTED_KIDS_TEAM_NAMES = ("MADAMADA", "YJC妹組(YJCダンススタジオ)", "奈代るな(TNG撮影会)")
_PROTECTED_KIDS_BASE_NAMES = tuple(dict.fromkeys(n.partition("(")[0].strip() for n in PROTECTED_KIDS_TEAM_NAMES))
_PROTECTED_KIDS_KEYS = frozenset(_norm_name(n) for n in PROTECTED_KIDS_TEAM_NAMES) \
    | frozenset(_norm_name(n) for n in _PROTECTED_KIDS_BASE_NAMES)
_PROTECTED_KIDS_TEXT_ALT = []
for _pk in PROTECTED_KIDS_TEAM_NAMES:
    _pk_base = _pk.partition("(")[0].strip()
    if _pk_base and _pk_base != _pk:
        # 이름 + 괄호 설명(전각/반각 괄호 · 공백 허용)을 한 덩어리로 지운다 — 괄호 설명만 남지 않게.
        _PROTECTED_KIDS_TEXT_ALT.append(r"%s\s*[（(][^）)]{0,24}[）)]" % re.escape(_pk_base))
    if _pk_base:
        _PROTECTED_KIDS_TEXT_ALT.append(re.escape(_pk_base))
_PROTECTED_KIDS_TEXT_RE = re.compile("|".join(_PROTECTED_KIDS_TEXT_ALT), re.I)
_PROTECTED_KIDS_TEXT_FIELDS = ("artist", "artistJa", "artistKo", "title", "titleJa", "titleKo",
                               "tour", "tourJa", "tourKo", "search", "searchJa", "searchKo")


def is_protected_kids_name(name) -> bool:
    """초등학생/키즈 보호 3팀(hold) 이름이면 True — 괄호 표기·대소문자 변형 포함."""
    s = str(name or "").strip()
    if not s:
        return False
    return bool(_PROTECTED_KIDS_TEXT_RE.fullmatch(s)) or _norm_name(s) in _PROTECTED_KIDS_KEYS


def scrub_protected_kids_text(text) -> str:
    """문자열 안에 섞인 보호 3팀 이름을 지운다 — 주변 구분자·중복 공백 정리 포함."""
    s = str(text or "")
    if not s or not _PROTECTED_KIDS_TEXT_RE.search(s):
        return s
    out = _PROTECTED_KIDS_TEXT_RE.sub(" ", s)
    out = re.sub(r"\s+", " ", out)
    out = re.sub(r"\s*([、,，・/／])\s*(?=[、,，・/／])", "", out)
    return out.strip(" 、,，・/／")


def drop_protected_kids_names(events: list):
    """공연 화면·검색·번역 사전에서 초등학생/키즈 보호 3팀 이름을 뺀다 → (이벤트 목록, 바꾼 곳 수).

    2027-01-01 P0: 카드 출연 칩 · data-search · card index 번역 사전(card_team_names)이 모두
    lineup·search 에서 나오므로, 여기서 lineup/lineupJa 항목과 제목·검색 문자열을 정리하면
    idol-stay.html 안에 이름이 0건이 된다. 이벤트 자체와 팀 DB 빈 hold 행은 유지한다.
    """
    changed = 0
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        for key, beside in (("lineup", "lineupJa"), ("lineupJa", "lineup")):
            lu = ev.get(key)
            if not isinstance(lu, list) or not lu:
                continue
            other = ev.get(beside)
            paired = isinstance(other, list) and len(other) == len(lu)
            drop_idx = set()
            for i, x in enumerate(lu):
                y = other[i] if paired else None
                if is_protected_kids_name(x) or is_protected_kids_name(y):
                    drop_idx.add(i)
            if drop_idx:
                ev[key] = [x for i, x in enumerate(lu) if i not in drop_idx]
                changed += 1
        for key in _PROTECTED_KIDS_TEXT_FIELDS:
            v = ev.get(key)
            if isinstance(v, str) and v:
                nv = scrub_protected_kids_text(v)
                if nv != v:
                    ev[key] = nv
                    changed += 1
    return events, changed


def is_placeholder_team_name(name: str) -> bool:
    """출연진 표기가 팀 이름이 아닌 안내문·빈칸·행사명·역할 주석이면 True (팀 DB·출연진 칩에 넣지 않는다)."""
    s = str(name or "").strip()
    return s in NON_TEAM_NAME_EXACT or bool(_PLACEHOLDER_TEAM_RE.search(s))


def strip_placeholder_lineup(ev: dict) -> bool:
    """이벤트의 lineup·lineupJa·search 에서 안내문 플레이스홀더를 뺸다(이벤트 자체는 유지).

    스냅샷·캐시(prev_events)에 남은 옛 출연진을 그대로 물려받는 경로(load_auto_events·
    attach_livehouse_details 캐시 히트)에서도 반드시 불러, '詳細画像をご確認下さい。' 같은
    안내문이 카드 '출연' 버튼으로 다시 새어 나오지 않게 한다.
    search 는 제목·회장의 기호 토큰(×·「」 등)을 건드리지 않도록, 안내문 문구 패턴과
    실제로 lineup 에서 뺸 토큰만 지운다.
    """
    changed = False
    removed = set()
    for key in ("lineup", "lineupJa"):
        lu = ev.get(key)
        if isinstance(lu, list) and lu:
            new_lu = []
            for x in lu:
                s = str(x).strip()
                if not s:
                    continue
                if is_placeholder_team_name(s):
                    removed.add(s.lower())
                    continue
                new_lu.append(x)
            if new_lu != lu:
                ev[key] = new_lu
                changed = True
    se = ev.get("search")
    if isinstance(se, str) and se:
        se2 = _PLACEHOLDER_MESSAGE_RE.sub(" ", se)
        kept = [t for t in se2.split(" ") if t and t not in removed]
        se2 = " ".join(kept)
        if se2 != se:
            ev["search"] = se2
            changed = True
    return changed


try:  # 2026-12-28 점거·죽은 X 핸들 12개 정본 목록(scripts/litlink_parse.py)
    from litlink_parse import REMOVED_X_HANDLES as _REMOVED_X_HANDLES
    _REMOVED_X_HANDLES = frozenset(str(h).lower() for h in _REMOVED_X_HANDLES)
except Exception:  # noqa: BLE001
    _REMOVED_X_HANDLES = frozenset()
# 2026-12-30 QA — 영구 제거 핸들(広瀬りむ @rimu_heroines · 八児姫愛 @yachirincho 포함)은 X·TikTok·Instagram 링크 모두 싣지 않는다.
REMOVED_HANDLES = _REMOVED_X_HANDLES | frozenset({"rimu_heroines", "yachirincho"})


def _removed_sns_handle(url: str) -> bool:
    """SNS URL 끝 핸들이 영구 제거 핸들(REMOVED_HANDLES)이면 True — X·TikTok·Instagram 모두 같은 핸들 기준."""
    s = str(url or "").strip().rstrip("/")
    if not s:
        return False
    seg = s.rsplit("/", 1)[-1].lstrip("@").lower()
    return bool(seg) and seg in REMOVED_HANDLES


_IG_TRACKING_URL_RE = re.compile(
    r"^(https?)://((?:[A-Za-z0-9-]+\.)*instagram\.com)(/[^\s?#]*)?(?:[?#].*)?$", re.I)
_IG_HANDLE_RE = re.compile(r"^[A-Za-z0-9_.]{1,30}$")


def clean_instagram_url(url) -> str:
    """Instagram URL을 정규형(https://www.instagram.com/<handle>)으로 맞춘다.

    · 추적 쿼리(?igsh=·?utm_source= 등)·프래그먼트(#)를 뗀다
    · 호스트 instagram.com·m.instagram.com 등 → www.instagram.com
    · 경로 첫 칸의 @ 제거 (/@handle/ → /handle/)
    끝 슬래시 유무는 원래 값을 유지한다(같은 계정 URL 로만 바꿔 팔로워 수치·링크 상태가 바뀌지 않게).
    핸들 형태가 아닌 인스타그램 URL(게시물 링크 등)은 추적 꼬리표만 떼고 나머지는 그대로 둔다.
    인스타그램 URL이 아니면 손대지 않는다."""
    s = str(url or "").strip()
    if not s:
        return s
    m = _IG_TRACKING_URL_RE.match(s)
    if not m:
        return s
    path = m.group(3) or ""
    trailing = path.endswith("/")
    segs = [p for p in path.split("/") if p]
    if len(segs) == 1:
        handle = segs[0].lstrip("@")
        if _IG_HANDLE_RE.match(handle):
            return "https://www.instagram.com/" + handle + ("/" if trailing else "")
    return m.group(1).lower() + "://" + m.group(2) + path


def _clean_member_profiles(items) -> list:
    """memberProfiles 정제: 이름만 필수, 사진은 assets/·https만, SNS는 https만 남긴다."""
    out = []
    if not isinstance(items, list):
        return out
    for m in items:
        if not isinstance(m, dict):
            continue
        name = str(m.get("name") or "").strip()
        name_ko = str(m.get("nameKo") or "").strip()
        if not name and not name_ko:
            continue
        item = {"name": name}
        if name_ko:
            item["nameKo"] = name_ko
        photo = str(m.get("photo") or "").strip()
        if photo.startswith(("assets/", "https://")):
            item["photo"] = photo
        for field in ("xUrl", "tiktokUrl", "instagramUrl", "showroomUrl"):
            url = str(m.get(field) or "").strip()
            if field == "instagramUrl":
                url = clean_instagram_url(url)  # 2026-12-31 — 추적 쿼리 꼬리표 제거 가드
            # 영구 제거 핸들(REMOVED_HANDLES)은 X 뿐 아니라 TikTok·Instagram 링크도 다시 싣지 않는다(2026-12-30 QA).
            if url.startswith("https://") and not _removed_sns_handle(url):
                item[field] = url
        for field in ("role", "color"):
            val = m.get(field)
            if isinstance(val, str) and val.strip():
                item[field] = val.strip()
        if m.get("excludeFromRanking") is True:
            item["excludeFromRanking"] = True  # K-POP 솔로 등 랭킹 제외 멤버(2026-12-28)
        if m.get("excludeFromPromotion") is True:
            item["excludeFromPromotion"] = True  # 초등학생 멤버 등 홍보 제외 멤버(2026-12-30 #114969·#114992)
        # 멤버 사진 출처(프로필 문서와 같은 값 보존 · 2026-12-29)
        p_src = str(m.get("photoSource") or "").strip()
        if p_src:
            item["photoSource"] = p_src
        p_src_url = str(m.get("photoSourceUrl") or "").strip()
        if p_src_url.startswith("https://"):
            item["photoSourceUrl"] = p_src_url
        out.append(item)
    return out


def load_team_profiles() -> dict:
    try:
        doc = load_json(TEAM_PROFILES_PATH)
    except Exception:  # noqa: BLE001 - 프로필 파일이 없으면 자동 규칙만으로 둔다
        doc = {}
    out = {}
    for row in (doc.get("teams") or []):
        if isinstance(row, dict) and row.get("name"):
            if is_excluded_team_name(row["name"]):
                continue
            out[_norm_name(row["name"])] = row
    return out


def _auto_genres(name: str) -> list:
    tags = []
    for rx, tag in GENRE_RULES:
        if tag not in tags and rx.search(name or ""):
            tags.append(tag)
    return [g for g in GENRE_TAGS if g in tags]


def _auto_gender(name: str):
    for rx, g in GENDER_NAME_RULES:
        if rx.search(name or ""):
            return g
    return None


# --------------------------------------------------------------------------- 자동 별칭 규칙 (2026-12-29 라운드5)
# 공연 라인업에 그룹명과 함께 개별 표기된 멤버 이름이 빈 팀 행(프로필·별칭 없음)으로 팀 DB 분모에
# 새는 것을 막는 보수적 자동 별칭 규칙(auto_dedup_proposal.md). 수동 별칭(TEAM_ALIASES·프로필
# aliases)이 항상 최우선이며, 이 규칙은 프로필도 수동 별칭도 없는 빈 팀 행에만 적용한다.
# 오탐 방지 가드:
#  · 라틴 문자만인 이름(예: YUI·sana·Ami)은 자동 승격 금지
#  · 3자 이하 짧은 이름·일반 명사(ことり·うな·ねこ 등)는 자동 승격 금지(후보 로그만)
#  · 솔로 병행(SOLO_RISK)·라운드4 보류 41건은 수동 확인 전 자동 승격 금지
#  · 괄호 안 그룹명은 프로필이 있고 members 명단도 있는 idol 그룹일 때만(멤버 명단 없는 그룹 금지)
#  · 멤버 인덱스는 프로필 members·memberProfiles·기존 별칭 행 이름만 사용
#  · 곡·커버 밴드·강사처럼 멤버가 아닌 이름은 AUTO_ALIAS_DENY 로 차단
AUTO_ALIAS_DENY = frozenset((
    "あけぼし☆りさいくる (LiSA)", "KATSU(angela)", "atsuko(angela)", "上杉真央(mAO)",
    # 2026-12-29 라운드8: "葉月(色彩RECORDS大阪/82回目の終身刑)" 는 82回目の終身刑 멤버 葉月 본인 표기로 확인돼
    # 수동 별칭(TEAM_ALIASES·프로필 aliases)으로 승격 — AUTO_ALIAS_DENY 에서만 뺀다.
    "三森みな",
))
AUTO_ALIAS_SOLO_RISK = frozenset((
    "芹澤優", "佐々木彩夏", "梅山恋和", "玉井詩織", "石田晴香", "藤江れいな", "百田夏菜子", "高城れに",
))
# 라운드4 보류 41건(held_round4.json) — 수동 확인 전 자동 승격 금지.
AUTO_ALIAS_R4_HELD = frozenset((
    "芹澤優", "AI", "ALM", "AiRI", "Ayaka", "HINA", "KIRI", "ReNa", "Rina", "hono", "あむ",
    "ちとせよしの", "みう", "みりあ", "めい", "ゆら", "佐々木彩夏",
    "宇佐木にの", "梅山恋和", "玉井詩織", "百田夏菜子",
    "石田晴香", "蓼丸いちれん", "藤江れいな", "陽向なつみ", "高城れに", "ことり", "うな", "ima", "ねこ", "ot",
))
# 2026-12-29 라운드9: R4_HELD 41건 중 별칭 high 10건(こんちゃん·たくみん·ふゆみ·み～こ·めあり·半澤みよこ·南歩唯·
# 成瀬るな·星奈れい·橘こよい)은 랭킹 members[].team 근거로 수동 별칭(TEAM_ALIASES·프로필 aliases)에 승격해 여기서 해제했다.
# (라운드8 별칭 8건은 자동 규칙과 무관하게 수동 별칭으로만 처리해 이 목록에 그대로 둔다.)
# 흔한 일반 명사·호칭 — 동명이인 위험(짧은 이름 가드와 함께 이중 차단).
AUTO_ALIAS_COMMON_NOUNS = frozenset((
    "ことり", "うな", "ねこ", "もも", "さくら", "あい", "はな", "ゆめ", "こころ", "ひめ", "みかん", "いちご", "すずめ",
))
_AUTO_PAREN_RE = re.compile(r"^(?P<base>.+?)[（(](?P<inner>[^()（）]{1,40})[)）]$")
_AUTO_JA_KO_RE = re.compile(r"[ぁ-んァ-ヶ一-龯가-힣]")
_AUTO_TITLE_SOLO_RE = re.compile(
    r"ワンマン|定期公演|単独公演|生誕|卒業|お披露目|ANNIVERSARY|ONEMAN|Last Live|presents|周年祭", re.I)
_AUTO_TITLE_BAN_RE = re.compile(
    r"対バン|フェス|サーキット|ゲスト|Guest|O\.?A|オープニングアクト|主催舞台|オーケストラ|交響楽団|先生|3マン|4MAN|2MAN|vs|×|ツーマン|PLAYLIST", re.I)


def _auto_alias_blocked(name: str, base: str) -> str:
    """자동 별칭 금지 가드 — 막히면 사유 문자열, 통과하면 빈 문자열."""
    nm, b = str(name or "").strip(), str(base or "").strip()
    if nm in AUTO_ALIAS_DENY or b in AUTO_ALIAS_DENY:
        return "deny"
    if nm in AUTO_ALIAS_SOLO_RISK or b in AUTO_ALIAS_SOLO_RISK:
        return "solo_risk"
    if nm in AUTO_ALIAS_R4_HELD or b in AUTO_ALIAS_R4_HELD:
        return "r4_held"
    if b and not _AUTO_JA_KO_RE.search(b):
        return "latin_only"
    if len(_norm_name(b)) <= 3:
        return "short_name"
    if b in AUTO_ALIAS_COMMON_NOUNS:
        return "common_noun"
    return ""


def _compute_auto_aliases(info: dict, profiles: dict, events: list, alias_map: dict):
    """보수적 자동 별칭 맵을 만든다 — 반환: (auto_map {행 key: (정본 프로필 key, 규칙)}, 후보 로그 list).

    규칙(프로필·이벤트 근거가 겹칠 때만 자동 승격):
      A  이름 괄호가 idol 그룹 프로필명이고, 괄호 앞 이름이 그 그룹 members 명단과 일치
      B  괄호 앞 이름이 프로필 멤버(또는 기존 별칭 행) 이름과 일치 — 후보 그룹이 여럿이면
         같은 이벤트 라인업에 그 그룹(또는 다른 멤버)이 있을 때만 하나로 확정
      C  단일 그룹 공연(제목에 그룹명·멤버명 + 単独公演·定期公演·生誕 등) 라인업의 기존 멤버 개별 표기
      D  2명 라인업 [그룹, 멤버] + 제목에 그룹·멤버 명기(생일·졸업·라스트 등)
      E  제목에 그룹명 + 라인업이 그 그룹 멤버 전원(그룹명은 라인업에 없음)
    """
    norm = _norm_name
    # 1) 그룹 후보 — 프로필이 있고 target_type=idol 이며 members 명단이 비어 있지 않은 팀만
    group_keys = {}                   # norm(그룹명) -> 프로필 key
    members_of = {}                   # 프로필 key -> set(norm 멤버명)
    members_only = {}                 # norm 멤버명 -> set(프로필 key)
    for k, p in (profiles or {}).items():
        if not isinstance(p, dict):
            continue
        if (TEAM_TARGET_OVERRIDES.get(k) or p.get("target_type") or "idol") != "idol":
            continue
        if TEAM_CATEGORY_OVERRIDES.get(k) == "artist":
            continue
        names = []
        if isinstance(p.get("members"), list):
            names += [str(m).strip() for m in p["members"] if str(m).strip()]
        for mp in (p.get("memberProfiles") or []):
            if isinstance(mp, dict) and str(mp.get("name") or "").strip():
                names.append(str(mp["name"]).strip())
        mem = {norm(m) for m in names if norm(m)}
        if not mem:
            continue
        gk = norm(p.get("name") or k) or k
        group_keys[gk] = k
        members_of[k] = mem
        for mk in mem:
            if mk != gk:
                members_only.setdefault(mk, set()).add(k)
    member_to_groups = {mk: set(v) for mk, v in members_only.items()}
    for ak, ck in (alias_map or {}).items():   # 기존 별칭 행 이름도 소속 멤버 후보(旧名 별칭 등)
        if ck in members_of and ak != ck:
            member_to_groups.setdefault(ak, set()).add(ck)

    # 2) 이벤트 컨텍스트 — 라인업 정규화 이름 집합과 제목(한 번만 훑는다)
    ev_rows = []                      # [(title, norm(title), frozenset(라인업 norm))]
    key_events = {}                   # 행 key -> [이벤트 index]
    for ev in (events or []):
        if not isinstance(ev, dict):
            continue
        if ev.get("cat") == "oshi" and not ev.get("targetType"):
            continue
        src = "portal" if ev.get("portal") else ("livehouse" if ev.get("auto") else "curated")
        ev_target = str(ev.get("targetType") or "idol").strip().lower()
        if ev_target not in TARGET_TYPES:
            ev_target = "idol"
        names = []
        if src == "curated" and ev.get("artist"):
            if not (ev_target == "idol" and event_format(ev) == "fes"):
                names.append(_team_clean(ev["artist"]))
        for x in (ev.get("lineup") or []):
            names.append(_team_clean(x))
        lk = set()
        for nm in names:
            if not nm or len(nm) > 40 or is_placeholder_team_name(nm):
                continue
            nk = norm(nm)
            if nk:
                lk.add(nk)
        if not lk:
            continue
        title = str(ev.get("artist") or "")
        ei = len(ev_rows)
        ev_rows.append((title, norm(title), frozenset(lk)))
        for nk in lk:
            key_events.setdefault(nk, []).append(ei)

    auto = {}
    logs = []
    for key, cur in (info or {}).items():
        if key in (profiles or {}) or key in (alias_map or {}):
            continue
        if TEAM_TARGET_OVERRIDES.get(key) in ("artist", "character"):
            continue
        if (cur.get("target_types") or set()) - {"idol"}:
            continue
        nm = str(cur.get("name") or "").strip()
        m = _AUTO_PAREN_RE.match(nm)
        base = m.group("base").strip() if m else nm
        inner = m.group("inner").strip() if m else ""
        hit = None
        # 규칙 A — 괄호가 idol 그룹명 + 괄호 앞 이름이 그 그룹 members 명단과 일치
        if m and inner and not re.match(r"^(元|旧|ex\.?|feat\.?|with\b)", inner, re.I):
            g = group_keys.get(norm(inner))
            if g is not None and norm(base) in members_of.get(g, ()):
                hit = ("A", g)
        # 규칙 B — 괄호 앞 이름이 프로필 멤버(또는 기존 별칭 행) 이름과 일치
        if hit is None and m and base:
            cands = {c for c in (member_to_groups.get(norm(base)) or ()) if c != key}
            if len(cands) == 1:
                hit = ("B", next(iter(cands)))
            elif len(cands) > 1:
                for ei in (key_events.get(key) or ()):
                    lk = ev_rows[ei][2]
                    res = set()
                    for c in cands:
                        gn = norm((profiles.get(c) or {}).get("name") or c)
                        if gn in lk or (members_of.get(c, set()) & lk):
                            res.add(c)
                    if len(res) == 1:
                        hit = ("B_event", next(iter(res)))
                        break
                    if len(res) > 1:
                        break
        # 규칙 C/D/E — 이벤트 문맥
        if hit is None:
            for ei in (key_events.get(key) or ()):
                title, tn, lk = ev_rows[ei]
                gs = {group_keys[x] for x in lk if x in group_keys}
                # 규칙 C — 단일 그룹 공연 라인업의 기존 멤버 개별 표기
                if len(gs) == 1 and not _AUTO_TITLE_BAN_RE.search(title) and _AUTO_TITLE_SOLO_RE.search(title):
                    g = next(iter(gs))
                    gn = norm((profiles.get(g) or {}).get("name") or g)
                    mem = members_of.get(g, set())
                    if len(mem) >= 2 and key in mem and key != gn:
                        unknown = [x for x in lk if x != gn and x not in mem]
                        if len(unknown) <= 1 and (gn in tn or any(x in tn for x in lk if x in mem)):
                            hit = ("C", g)
                            break
                # 규칙 D — 2명 라인업 [그룹, 멤버] + 제목에 그룹/멤버 명기
                if len(lk) == 2 and not _AUTO_TITLE_BAN_RE.search(title):
                    other = [x for x in lk if x != key]
                    if other and other[0] in group_keys:
                        g = group_keys[other[0]]
                        gn = norm((profiles.get(g) or {}).get("name") or g)
                        if key in members_of.get(g, set()) and (norm(base) in tn or gn in tn):
                            hit = ("D", g)
                            break
                # 규칙 E — 제목에 그룹명, 라인업엔 그 그룹 멤버만
                if not gs:
                    common = set(members_only.get(next(iter(lk))) or ())
                    for x in lk:
                        common &= (members_only.get(x) or set())
                        if not common:
                            break
                    for g in sorted(common):
                        gn = norm((profiles.get(g) or {}).get("name") or g)
                        if len(gn) >= 4 and gn in tn and lk <= members_of.get(g, set()):
                            hit = ("E", g)
                            break
                    if hit is not None:
                        break
        if hit is None:
            continue
        rule, g = hit
        canon_name = str((profiles.get(g) or {}).get("name") or g)
        blocked = _auto_alias_blocked(nm, base)
        if blocked:
            logs.append({"name": nm, "aliasOf": canon_name, "rule": rule, "reason": "blocked:" + blocked})
            continue
        auto[key] = (g, rule)
    return auto, logs


# --------------------------------------------------------------------------- 1인(솔로) 팀 소개 정규화
# 2026-12-31 아이미 QA 파트 B(남은 P1) — members/memberProfiles 가 실제로 1명(솔로)인데 bioJa 가
# 「…は…を拠点に活動するアイドルグループ。現在1人で活動中。」 로 적힌 팀을 「ソロアイドル」 로 정리한다.
#  · 1인 근거가 소개문 안에 있을 때만 바꾼다 — 現在1人で活動中 / メンバー1人 / 1人組アイドルグループ.
#  · 다인조 그룹인데 멤버 1명만 DB 에 있는 팀(예: bae<3 · CoCoRo学園 · 千愛ももこ)은 1인 근거가 없어 건드리지 않는다(오치환 방지).
#  · 표시 레이어(assets/team-card.js soloBioText)와 같은 문구 규칙 — 데이터에서 먼저 정리해도 표시 결과는 같다.
_SOLO_JA_HINT_RE = re.compile(r"現在1人で活動中|メンバー1人|1人組アイドルグループ")


def solo_idol_bio_ja(text: str) -> str:
    """1인 팀(솔로) 확정 소개문의 アイドルグループ 표기를 ソロアイドル 로 바꾼다(1인 근거가 있을 때만)."""
    t = str(text or "")
    if not t or not _SOLO_JA_HINT_RE.search(t):
        return t
    t = t.replace("1人組アイドルグループ", "ソロアイドル")
    if "現在1人で活動中" in t:
        t = re.sub(r"現在1人で活動中。?", "", t).replace("アイドルグループ", "ソロアイドル")
    elif "メンバー1人" in t:
        t = re.sub(r"メンバー1人。?", "", t)
        t = re.sub(r"アイドルグループ。?", "ソロアイドル。", t)
    return t


def solo_idol_bio_ko(text: str) -> str:
    """KO 소개문 「아이돌 그룹」 → 「1인 솔로 아이돌」(1인 근거가 있을 때만 · JS soloBioText 와 같은 문구)."""
    t = str(text or "")
    if not t:
        return t
    if re.search(r"1인\s*아이돌\s*그룹", t) or (re.search(r"아이돌\s*그룹", t) and re.search(r"(현재\s*)?멤버\s*1명", t)):
        t = re.sub(r"1인\s*아이돌\s*그룹", "1인 솔로 아이돌", t)
        t = re.sub(r"아이돌\s*그룹", "1인 솔로 아이돌", t)
        t = re.sub(r"(^|[.。]\s*)(현재\s*)?멤버\s*1명[.。]?", r"\1", t)
        t = re.sub(r"\s+$", "", t)
    return t


def _profile_member_names(row: dict) -> list:
    """프로필·팀 행의 members + memberProfiles 이름(중복 제거) — 1인(솔로) 판정용."""
    names = []
    if isinstance(row.get("members"), list):
        names += [str(x).strip() for x in row["members"] if str(x).strip()]
    for mp in (row.get("memberProfiles") or []):
        if isinstance(mp, dict) and str(mp.get("name") or "").strip():
            names.append(str(mp["name"]).strip())
    return list(dict.fromkeys(names))


def solo_idol_bio(text: str, ja: bool, row: dict) -> str:
    """1인(솔로) 팀으로 확인된 행에만 1인 소개 정규화를 적용한다(그 외 행은 원문 그대로)."""
    if not isinstance(text, str) or not text:
        return text
    if not (len(_profile_member_names(row)) == 1 or row.get("memberCount") == 1):
        return text
    return solo_idol_bio_ja(text) if ja else solo_idol_bio_ko(text)


def build_teams_doc(events: list, profiles: dict, now: datetime.datetime, prev_teams: list = None):
    """이벤트 출연진에서 팀 목록을 만들고 성별·구분·장르·target_type을 붙인다.
    규칙: 수동 프로필(profiles) > 출처 기본값(수동 큐레이션 cat, 지하계 포털=underground) >
    이름 키워드(성별·장르) 만 사용한다. 판단 근거가 없으면 null/빈 목록으로 둔다."""
    info = {}
    for ev in events:
        cat = ev.get("cat")
        # 팝업·오시카츠 카드는 팀 이벤트가 아니다. 다만 targetType 이 명시된 대형 공연(가수·2.5D)은 담는다.
        if cat == "oshi" and not ev.get("targetType"):
            continue
        src = "portal" if ev.get("portal") else ("livehouse" if ev.get("auto") else "curated")
        ev_target = str(ev.get("targetType") or "idol").strip().lower()
        if ev_target not in TARGET_TYPES:
            ev_target = "idol"
        names = []
        if src == "curated" and ev.get("artist"):
            # 페스티벌(아이돌 대상)의 공연명은 팀명이 아니다 — 출연진(lineup)만 팀으로 담는다.
            # (見放題東京·RADIO CRAZY 같은 oshi 아티스트 대상 페스티벌은 의도된 분류라 그대로 둔다.)
            if not (ev_target == "idol" and event_format(ev) == "fes"):
                names.append(_team_clean(ev["artist"]))
        for x in (ev.get("lineup") or []):
            names.append(_team_clean(x))
        for nm in names:
            if not nm or len(nm) > 40 or is_placeholder_team_name(nm) or is_excluded_team_name(nm):
                continue
            key = _norm_name(nm)
            if not key:
                continue
            cur = info.setdefault(key, {"name": nm, "sources": set(), "curated_cats": set(), "events": 0,
                                       "target_types": set()})
            cur["sources"].add(src)
            cur["target_types"].add(ev_target)
            if src == "curated":
                cur["curated_cats"].add(cat)
            cur["events"] += 1

    teams = []
    index = {}
    # 별칭(aliases) → 정본 프로필 키. 예: 'J.Y. Park (박진영)' 카드 라벨도 'J.Y. Park' 레코드로 매칭.
    alias_map = {}
    for alias, canon in TEAM_ALIASES.items():
        akey, ckey = _norm_name(alias), _norm_name(canon)
        if akey and ckey:
            alias_map.setdefault(akey, ckey)
    for pkey, prow in (profiles or {}).items():
        if not isinstance(prow, dict):
            continue
        for alias in (prow.get("aliases") or []):
            akey = _norm_name(str(alias))
            if akey and akey != pkey:
                alias_map.setdefault(akey, pkey)
    # 2026-12-29 라운드4 — 프로필만 있는 팀(PROFILE_ONLY_TEAM_KEYS)도 팀 DB 에 포함한다(이벤트가 없으면 info 에 없음).
    for ponly in sorted(PROFILE_ONLY_TEAM_KEYS):
        if ponly in info:
            continue
        prow = (profiles or {}).get(ponly)
        if not isinstance(prow, dict):
            continue
        if is_excluded_team_name(prow.get("name") or ponly):
            continue
        info[ponly] = {"name": prow.get("name") or ponly, "sources": set(), "curated_cats": set(),
                       "events": 0, "target_types": {"idol"}}
    # 2026-12-31 — 정본 팀 캐리오버(keep-list): 직전 팀 DB(data/idol_teams.json)에 있던 정본 팀
    #  (프로필·분류 오버라이드·수동 별칭·랭킹/고정 프로필 전용)이 공연 종료·출처 갱신으로 이벤트에서 빠져도
    #  eventCount 0 팀 행으로 유지한다. 정본 분류가 없는 단발 공연 팀(진짜 롤오버)은 그대로 빠진다.
    if prev_teams:
        canon_keep = _canonical_team_keep_keys(profiles)
        for prow in prev_teams:
            if not isinstance(prow, dict):
                continue
            pname = str(prow.get("name") or "").strip()
            pkey = _norm_name(pname)
            if not pkey or pkey in info or pkey not in canon_keep:
                continue
            if is_placeholder_team_name(pname) or is_excluded_team_name(pname):
                continue
            ptt = str(prow.get("target_type") or "idol").strip().lower()
            info[pkey] = {"name": pname, "sources": set(), "curated_cats": set(),
                          "events": 0, "target_types": {ptt} if ptt in TARGET_TYPES else {"idol"}}
    # 2026-12-29 라운드5 — 개인 멤버 행이 팀 DB 분모로 새지 않도록 보수적 자동 별칭 규칙(A~E).
    # 수동 alias_map(TEAM_ALIASES·프로필 aliases)이 항상 최우선이다.
    auto_alias_map, auto_alias_log = _compute_auto_aliases(info, profiles, events, alias_map)
    if auto_alias_map or auto_alias_log:
        _rule_counts = {}
        for _c, _r in auto_alias_map.values():
            _rule_counts[_r] = _rule_counts.get(_r, 0) + 1
        print("IDOL_AUTO_ALIAS applied=%d %s candidates=%d" % (
            len(auto_alias_map),
            " ".join("%s=%d" % (_r, _rule_counts[_r]) for _r in sorted(_rule_counts)),
            len(auto_alias_log)))
        for _k, (_c, _r) in sorted(auto_alias_map.items(), key=lambda kv: (kv[1][1], kv[0])):
            print("  AUTO_ALIAS [%s] %s -> %s" % (_r, info[_k]["name"], (profiles.get(_c) or {}).get("name") or _c))
    for key, cur in info.items():
        name = TEAM_DISPLAY_NAME_OVERRIDES.get(key, cur["name"])
        prof = profiles.get(key) or {}
        alias_of = None
        if not prof and key in alias_map:
            canon = profiles.get(alias_map[key]) or {}
            if canon:
                prof = canon
                alias_of = canon.get("name") or None
        elif not prof and key in auto_alias_map:
            canon = profiles.get(auto_alias_map[key][0]) or {}
            if canon:
                prof = canon
                alias_of = canon.get("name") or None
        if key in TEAM_CATEGORY_OVERRIDES:
            category = TEAM_CATEGORY_OVERRIDES[key]
        elif "category" in prof:
            category = prof.get("category")
        elif cur["curated_cats"] & {"kpop", "jidol"}:
            category = "major"
        elif "chika" in cur["curated_cats"]:
            category = "underground"
        elif cur["sources"] & {"portal", "livehouse"}:
            category = "underground"     # 지하계 포털·라이브하우스 출처 기본값
        else:
            category = None
        if "gender" in prof:
            gender = prof.get("gender")
        else:
            gender = _auto_gender(name)
        if "genres" in prof:
            genres = [g for g in GENRE_TAGS if g in (prof.get("genres") or [])]
            genres += [g for g in (prof.get("genres") or []) if g not in genres]
        else:
            genres = _auto_genres(name)
        non_idol = sorted((cur.get("target_types") or set()) - {"idol"})
        default_target = non_idol[0] if non_idol else "idol"
        target_type = TEAM_TARGET_OVERRIDES.get(key) or prof.get("target_type") or default_target
        # 정본 가드(2026-12-31) — artist·character 는 '地下' 배지를 붙이지 않는다(test_oshiste_artist_badge).
        # 페스티벌(targetType=artist) 라인업과 지하 포털 라인업에 함께 나온 팀도 artist 가 붙는 순간 underground 를 해제한다.
        if target_type == "artist" and category == "underground":
            category = "artist"
        elif target_type == "character" and category == "underground":
            category = None
        row = {
            "name": name,
            "gender": gender,
            "category": category,
            "genres": genres,
            "target_type": target_type,
            "sources": sorted(cur["sources"]),
            "eventCount": cur["events"],
            "evidence": prof.get("evidence", ""),
        }
        # 별칭 전용 행은 속성(성별·구분·장르)만 정본에서 빌리고 프로필 사본(사진·소개·링크)은
        # 두지 않는다 — 상세 프로필 집계가 같은 레코드를 두 번 세지 않게 한다. 카드 모달은
        # team-card.js 가 aliases 로 정본 레코드를 찾는다.
        if alias_of:
            row["aliasOf"] = alias_of
            # 랭킹·홍보 제외 플래그(2026-12-29 · 天神娘 등)는 별칭 행에도 복사 — 별칭 행 이름으로 들어온 이벤트도
            # 홍보 목록(TOP 10·이달의 신인)에서 빠지게 한다.
            if prof.get("excludeFromRanking") is True:
                row["excludeFromRanking"] = True
            if prof.get("excludeFromPromotion") is True:
                row["excludeFromPromotion"] = True
            # 초등학생 개인정보 보호 필드(2026-12-30 #114992)도 별칭 행에 복사 — 별칭 행 모달에서도 사진·멤버 X 링크를 싣지 않고 보호 안내를 보여 준다.
            if prof.get("hidePhotosAndMemberX") is True:
                row["hidePhotosAndMemberX"] = True
            if isinstance(prof.get("privacyNotice"), dict) and prof.get("privacyNotice"):
                row["privacyNotice"] = dict(prof["privacyNotice"])
            # 활동 거점(base·baseKo)도 정본 속성이라 별칭 행에 복사한다(2027-01-01 지역별 프로필 커버리지 —
            # 별칭 행이 정본의 base 를 못 받아 미분류로 남던 문제). 정본에 없으면 비운다.
            if prof.get("base"):
                row["base"] = prof["base"]
            if prof.get("baseKo"):
                row["baseKo"] = prof["baseKo"]
            if has_ja(name):
                row["nameKo"] = ja_to_ko(name)
            teams.append(row)
            index[key] = row
            continue
        # 프로필 카드용 선택 필드 — 수동 확인 프로필에 있는 값만 그대로 옮긴다.
        for opt in TEAM_OPTIONAL_FIELDS:
            val = prof.get(opt)
            if opt == "links" and isinstance(val, dict):
                val = {k: v.strip() for k, v in val.items()
                       if isinstance(v, str) and v.strip().startswith(("https://", "http://"))}
                if "instagram" in val:
                    val["instagram"] = clean_instagram_url(val["instagram"])
            if opt == "photo" and isinstance(val, str):
                val = val.strip()
                if not val.startswith(("assets/", "https://", "http://")):
                    val = ""
            if opt == "memberProfiles":
                val = _clean_member_profiles(val)
            if opt in ("bioJa", "bio") and isinstance(val, str):
                # 2026-12-31 — 1인(솔로) 팀 소개 정규화(アイドルグループ → ソロアイドル). 자동 동기화마다 되돌아가지 않게 생성기에서 막는다.
                val = solo_idol_bio(val, opt == "bioJa", prof)
            if val not in (None, "", [], {}):
                row[opt] = val
        # KO 표시용 이름 음역(원본 name·members 는 일본어 그대로 두고 표시 레이어만 추가)
        if has_ja(name):
            row["nameKo"] = ja_to_ko(name)
        mem = row.get("members")
        if isinstance(mem, list):
            given_ko = prof.get("membersKo")
            # 독음이 확정되지 않아 원문 이름을 그대로 폴백하는 멤버(예: 天ヶ瀬りあ, 瑚々)는
            # 같은 자리의 원문 이름과 정확히 같을 때만 허용한다. 추측 음역으로 덮지 않는다.
            ko_ok = (isinstance(given_ko, list) and len(given_ko) == len(mem)
                     and all(isinstance(x, str) and x.strip() for x in given_ko)
                     and all((not has_ja(x)) or x.strip() == str(m).strip()
                             for x, m in zip(given_ko, mem)))
            if ko_ok:
                row["membersKo"] = [x.strip() for x in given_ko]
            elif any(has_ja(str(m)) for m in mem):
                row["membersKo"] = [ja_to_ko(str(m)) for m in mem]
        teams.append(row)
        index[key] = row
    # 괄호 너비 등 표기만 다른 별칭 행(예: バブロス(BubRoS.W.A.T) ↔ 프로필 alias バブロス（BubRoS.W.A.T）)은
    # 정본 aliases 목록에 실제 행 표기도 남긴다 — 데이터만 봐도 별칭 행이 정본에 연결됨을 알 수 있게 한다.
    for row in teams:
        canon_key = _norm_name(str(row.get("aliasOf") or ""))
        if not canon_key:
            continue
        canon_row = index.get(canon_key)
        if canon_row is None or canon_row is row:
            continue
        aliases = canon_row.get("aliases")
        if not isinstance(aliases, list):
            aliases = []
            canon_row["aliases"] = aliases
        if row["name"] not in aliases:
            aliases.append(row["name"])
    teams.sort(key=lambda r: (-r["eventCount"], r["name"]))
    counts = {
        "teams": len(teams),
        "gender": {k: sum(1 for t in teams if t["gender"] == k) for k in ("male", "female", "mixed", None)},
        "category": {k: sum(1 for t in teams if t["category"] == k) for k in ("underground", "major", "artist", None)},
        "genres": {g: sum(1 for t in teams if g in t["genres"]) for g in GENRE_TAGS},
        "target_type": {k: sum(1 for t in teams if t["target_type"] == k) for k in TARGET_TYPES},
        "with_genres": sum(1 for t in teams if t["genres"]),
    }
    counts["gender"] = {(k or "null"): v for k, v in counts["gender"].items()}
    counts["category"] = {(k or "null"): v for k, v in counts["category"].items()}
    doc = {"schema": 1, "generatedAt": now.isoformat(timespec="seconds"),
           "note": "팀 단위 속성. gender=male/female/mixed/null · category=underground/major/artist/null · genres=複数タグ · target_type=idol/artist/character/celebrity. 근거 없는 값은 비움(null/[]).",
           "counts": counts, "teams": teams}
    return doc, index


def event_team_attrs(ev: dict, index: dict) -> dict:
    explicit = str(ev.get("targetType") or "").strip().lower()
    targets = [explicit] if explicit in TARGET_TYPES else []
    if ev.get("cat") == "oshi":
        return {"genders": [], "categories": [], "genres": [], "targets": targets or ["idol"]}
    names = []
    if ev.get("artist") and not ev.get("auto"):
        names.append(_team_clean(ev["artist"]))
    for x in (ev.get("lineup") or []):
        names.append(_team_clean(x))
    g, c, gn = [], [], []
    for nm in names:
        t = index.get(_norm_name(nm))
        if not t:
            alias = TEAM_ALIASES.get(str(nm).strip())
            if alias:
                t = index.get(_norm_name(alias))
        if not t:
            continue
        if t.get("gender") and t["gender"] not in g:
            g.append(t["gender"])
        if t.get("category") and t["category"] not in c:
            c.append(t["category"])
        for x in (t.get("genres") or []):
            if x not in gn:
                gn.append(x)
        tt = str(t.get("target_type") or "").strip().lower()
        if tt in TARGET_TYPES and tt not in targets:
            targets.append(tt)
    gn.sort(key=lambda x: GENRE_TAGS.index(x) if x in GENRE_TAGS else 99)
    if not targets:
        targets = ["idol"]
    return {"genders": g, "categories": c, "genres": gn, "targets": targets}


def event_is_non_idol_artist(ev: dict) -> bool:
    """출연진이 전부 비아이돌 아티스트(또는 캐릭터)인 공연인가 — 진짜 아이돌·연예인이 한 팀이라도 있으면 False.

    2027-01-01 긴급 수리(세나님 IMG_5611·5612): 포털 자동 수집은 모든 공연을 cat='chika' 로 만들기
    때문에, 팀 DB 에서 target_type/category 가 artist 로 정정된 공연(HIROMI 등)도 地下アイドル 탭에
    섞여 나왔다. teamAttrs.targets 는 출연진 전체 팀 target_type 의 합집합(명시 targetType 포함)이라
    합동 공연(진짜 地下アイドル + artist)은 'idol' 이 targets 에 남아 여기서 걸러진다(chika 유지).
    """
    ta = ev.get("teamAttrs") or {}
    targets = {str(t).strip().lower() for t in (ta.get("targets") or []) if str(t).strip()}
    cats = {str(c).strip().lower() for c in (ta.get("categories") or []) if str(c).strip()}
    if not targets and not cats:
        return False
    if targets & {"idol", "celebrity"}:
        return False
    if cats & {"underground", "major"}:
        return False
    return "artist" in targets or "artist" in cats


def apply_artist_cat(events: list) -> int:
    """출연진 전원이 비아이돌 아티스트인 공연의 cat 을 'chika' → 'artist' 로 바로잡는다.

    - 대상: cat 이 'chika' 이고 event_is_non_idol_artist() 가 True 인 카드만.
    - 합동 공연(idol + artist)은 대상이 아니다 — 地下アイドル 탭에 그대로 남는다(오탐 방지).
    - cat='oshi'·'kpop'·'jidol' 등 이미 정해진 다른 분류는 건드리지 않는다.
    반환값: 바뀐 카드 수.
    """
    changed = 0
    for ev in events or []:
        if not isinstance(ev, dict) or str(ev.get("cat") or "") != "chika":
            continue
        if not event_is_non_idol_artist(ev):
            continue
        ev["cat"] = "artist"
        ev["catLabel"] = CAT_LABEL["artist"]
        changed += 1
    return changed


def render_team_row(ev: dict) -> str:
    ta = ev.get("teamAttrs") or {}
    gmap = {"male": ("남성", "男性"), "female": ("여성", "女性"), "mixed": ("혼성", "混成")}
    cmap = {"underground": ("지하", "地下"), "major": ("메이저", "メジャー")}
    bits = ""
    for g in (ta.get("genders") or []):
        if g in gmap:
            bits += '<span class="act-chip team-chip" data-ko="%s" data-ja="%s">%s</span>' % (
                gmap[g][0], gmap[g][1], gmap[g][0])
    for c in (ta.get("categories") or []):
        if c in cmap:
            bits += '<span class="act-chip team-chip" data-ko="%s" data-ja="%s">%s</span>' % (
                cmap[c][0], cmap[c][1], cmap[c][0])
    for gn in (ta.get("genres") or []):
        ko = GENRE_LABEL_KO.get(gn, gn)
        bits += '<span class="act-chip genre-chip" data-ko="%s" data-ja="%s">%s</span>' % (esc(ko), esc(gn), esc(ko))
    if not bits:
        return ""
    return _ei_row("팀 정보", "チーム情報", bits)


# --------------------------------------------------------------------------- render

def dday_of(ev: dict, today: datetime.date):
    start = datetime.date.fromisoformat(ev["start"])
    end = datetime.date.fromisoformat(ev["end"])
    ds = (start - today).days
    de = (end - today).days
    if de < 0:
        return "종료", "past"
    if ds <= 0 <= de:
        return ("D-DAY" if start == end else "진행 중"), "live"
    return "D-%d" % ds, ("soon" if ds <= 14 else "")


def md(day: datetime.date) -> str:
    return "%d/%d" % (day.month, day.day)


# 아이돌 관련 키워드(공연명이 아이돌 무대임을 알려 주는 단서) — 시각적 구분용.
_IDOL_KW = re.compile(
    r"(?<![A-Za-z])(?:idol|live|fes|sp|girls|oneman|one[\s\-]?man)(?![A-Za-z])"
    r"|アイドル|아이돌|生誕|対バン|ワンマン|フェス|ガールズ|ライブ|推し|定期公演|単独公演|単独|단독",
    re.I,
)
# 제목 하이라이트(<mark class="kw-mark">) 전용 — 'SP'는 'スペシャル'의 준말이라 공연명에 흔해서
# 단독으로는 강조하지 않는다(2026-12-27 세나님 지시 · IMG_5446 '〜2026年もありがとSP♡〜').
# 키워드 배지·라이브하우스 필터 판정(_IDOL_KW)은 그대로 둔다.
_IDOL_KW_HL = re.compile(
    r"(?<![A-Za-z])(?:idol|live|fes|girls|oneman|one[\s\-]?man)(?![A-Za-z])"
    r"|アイドル|아이돌|生誕|対バン|ワンマン|フェス|ガールズ|ライブ|推し|定期公演|単独公演|単独|단독",
    re.I,
)


def has_idol_keyword(ev: dict) -> bool:
    return bool(_IDOL_KW.search("%s %s" % (ev.get("artist") or "", ev.get("tour") or "")))


def highlight_idol_keyword(text) -> str:
    """공연명 안의 아이돌 키워드만 <mark class="kw-mark"> 로 감싸고 나머지는 HTML escape.

    2026-12-31 세나님 지시(IMG_5586 vol.629): 같은 키워드(대소문자 무시)는 제목당 첫 1회만
    감싼다 — 'ガールズ×ガールズ×ガールズ vol.629' 처럼 반복되는 제목이 3연속 박스로
    끊겨 보이지 않게. 두 번째 이후 같은 키워드는 일반 텍스트로 이어 붙인다.
    """
    s = "" if text is None else str(text)
    out, pos, seen = [], 0, set()
    for m in _IDOL_KW_HL.finditer(s):
        word = m.group(0)
        key = word.casefold()
        if key in seen:
            continue
        seen.add(key)
        out.append(esc(s[pos:m.start()]))
        out.append('<mark class="kw-mark">%s</mark>' % esc(word))
        pos = m.end()
    out.append(esc(s[pos:]))
    return "".join(out)


def highlight_idol_keyword_nowrap(text) -> str:
    """공연명 안의 아이돌 키워드 <mark class="kw-mark"> 와 함께, 끝 `!`/`!!` 토막을
    <span class="nw">(white-space: nowrap)</span> 로 묶는다(Safari 포함 감탄부호 쪼개짐 방지).

    키워드 강조가 없을 때(자동 카드)는 oshiste_landing.protect_title_html 로 충분하다.
    """
    s = re.sub(r"\s+([!！])", r"\1", "" if text is None else str(text))
    kw_ranges, seen = [], set()
    for m in _IDOL_KW_HL.finditer(s):
        word = m.group(0)
        key = word.casefold()
        if key in seen:
            continue
        seen.add(key)
        kw_ranges.append((m.start(), m.end()))
    items = [("<span class=\"nw\">", "</span>", a, b) for a, b in oshiste_landing.title_nowrap_ranges(s)]
    items += [("<mark class=\"kw-mark\">", "</mark>", a, b) for a, b in kw_ranges]
    events = []
    for op, cl, a, b in items:
        events.append((a, 1, -(b - a), op))   # 열기: 바깥(긴 것) 먼저
        events.append((b, 0, (b - a), cl))     # 닫기: 안쪽(짧은 것) 먼저 · 같은 자리에서 닫기가 먼저
    events.sort(key=lambda e: (e[0], e[1], e[2]))
    out, pos, i = [], 0, 0
    while i < len(events):
        p = events[i][0]
        if p > pos:
            out.append(esc(s[pos:p]))
        while i < len(events) and events[i][0] == p:
            out.append(events[i][3])
            i += 1
        pos = p
    if pos < len(s):
        out.append(esc(s[pos:]))
    return "".join(out)


# --------------------------------------------------------------------------- event info (공연 상세)

_DETAIL_PLACEHOLDER_TIME = ("공식 안내 확인", "공식 일정 확인", "공식 스케줄 확인", "추후 공개",
                            "영업시간 내 상시", "운영시간 내 상시", "기간 한정 운영", "6일간 총 8공연")


def _info_chip(label, url, cls=""):
    lab_ko, lab_ja = _pair(label, "ticketLabel")
    t_ko, t_ja = "%s ↗" % lab_ko, "%s ↗" % lab_ja
    return ('<a class="info-chip%s" href="%s" target="_blank" rel="noopener" %s>%s</a>'
            % ((" " + cls) if cls else "", esc(url), _pair_attrs(esc(t_ko), esc(t_ja)), esc(t_ko)))


def _artist_link_chips(artist_links, mini: bool = False) -> str:
    """출연팀 공식 사이트·X·YouTube 링크 칩. 확인된 URL만 넘어온다.

    미니앱은 고유 링크 100개 상한이 있어 X 링크만 싣는다(기존 미니앱 카드와 동일).
    """
    out = []
    for al in artist_links or []:
        if not isinstance(al, dict):
            continue
        name = str(al.get("name") or "").strip()
        nm_ko, nm_ja = _pair(name, "artist")
        for kind, word_ko, word_ja in (("site", "공식 사이트", "公式サイト"), ("x", "X", "X"),
                                       ("youtube", "YouTube", "YouTube")):
            if mini and kind != "x":
                continue
            url = str(al.get(kind) or "").strip()
            if not url.startswith("http"):
                continue
            prefix = ('<span data-ko="%s" data-ja="%s">%s</span> ' % (esc(nm_ko), esc(nm_ja), esc(nm_ko))) if name else ""
            if word_ko == word_ja:
                inner = prefix + esc(word_ja)
            else:
                inner = prefix + '<span data-ko="%s" data-ja="%s">%s</span>' % (esc(word_ko), esc(word_ja), esc(word_ko))
            out.append('<a class="info-chip artist-chip" href="%s" target="_blank" rel="noopener">%s ↗</a>'
                       % (esc(url), inner))
    return "".join(out)


def _time_display(ev):
    """(표시문, 확인됨 여부)."""
    if ev.get("openTime") and ev.get("startTime"):
        return "OPEN %s / START %s" % (ev["openTime"], ev["startTime"]), True
    if ev.get("timeText"):
        return str(ev["timeText"]), True
    t = (ev.get("time") or "").strip()
    if t and t not in _DETAIL_PLACEHOLDER_TIME and re.search(r"\d{1,2}:\d{2}", t):
        return t, True
    return "", False


def event_has_detail(ev: dict) -> bool:
    return bool(ev.get("lineup") or ev.get("price") or ev.get("ticketLinks") or ev.get("artistLinks")
                or ev.get("openTime") or ev.get("timeText") or ev.get("detailUrl") or ev.get("station")
                or venue_info(ev.get("venue")))


def _ei_row(key_ko, key_ja, val_html, cls=""):
    return ('<div class="ei-row"><span class="ei-key" data-ko="%s" data-ja="%s">%s</span>'
            '<div class="ei-val%s">%s</div></div>'
            % (esc(key_ko), esc(key_ja), esc(key_ko), (" " + cls) if cls else "", val_html))


def _sale_parts(value):
    """'2026-12-26T22:00+09:00' / '2026-12-26' → ('YYYY-MM-DD', 'HH:MM' 또는 '')."""
    s = str(value or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{1,2}):(\d{2}))?", s)
    if not m:
        return "", ""
    date = "%s-%s-%s" % (m.group(1), m.group(2), m.group(3))
    hm = "%02d:%s" % (int(m.group(4)), m.group(5)) if m.group(4) else ""
    return date, hm


def _sale_md(value):
    date, _ = _sale_parts(value)
    if not date:
        return ""
    return "%d/%d" % (int(date[5:7]), int(date[8:10]))


def _sale_detail_dt(value):
    date, hm = _sale_parts(value)
    if not date:
        return ""
    d = "%d/%d/%d" % (int(date[0:4]), int(date[5:7]), int(date[8:10]))
    return ("%s %s" % (d, hm)) if hm else d


_SALE_STATUS_LABEL = {"open": ("판매 중", "受付中"), "upcoming": ("예정", "開始前"), "closed": ("마감", "終了")}
_WALKIN_LABEL = {"ok": ("당일권 가능", "当日券あり"), "ng": ("당일권 없음", "当日券なし"),
                 "unknown": ("당일권 확인 필요", "当日券要確認")}
_WALKIN_DETAIL_LABEL = {"ok": ("가능", "あり"), "ng": ("불가", "なし"),
                       "unknown": ("공식 확인 필요", "公式情報で要確認")}


def _sale_short_label(sale):
    """1줄 요약용 짧은 회차 이름 (KO, JA)."""
    ja_l = str(sale.get("labelJa") or "")
    ko_l = str(sale.get("labelKo") or "")
    kind = str(sale.get("kind") or "")
    if "先行" in ja_l:
        return "선행", "先行"
    if kind == "lottery" or "抽選" in ja_l:
        return "추첨", "抽選"
    if "一般" in ja_l:
        return "일반", "一般"
    if kind == "first" or "先着" in ja_l:
        return "선착", "先着"
    if "当日" in ja_l:
        return "당일", "当日"
    if "前売" in ja_l:
        return "사전", "前売"
    if ko_l and ja_l and not has_ja(ko_l) and not has_ko(ja_l):
        return ko_l, ja_l
    if kind == "lottery":
        return "추첨", "抽選"
    if kind == "first":
        return "선착", "先着"
    return "판매", "販売"


def _sale_span_text(sale):
    s_md = _sale_md(sale.get("start"))
    e_md = _sale_md(sale.get("end"))
    if s_md and e_md:
        return "%s~%s" % (s_md, e_md)
    if s_md:
        return "%s~" % s_md
    if e_md:
        return "~%s" % e_md
    return ""


def ticket_sale_summary(ev: dict, now: datetime.datetime = None) -> dict:
    """카드 1줄 요약 문구 — {"ko", "ja", "source"}. 판매 일정이 없으면 공식 페이지 확인 안내."""
    if now is None:
        now = datetime.datetime.now(JST)
    sales = _finalize_ticket_sales(ev.get("ticketSales"), now)
    sales = [s for s in sales if _sale_span_text(s)]
    ko_parts, ja_parts = [], []
    for s in sales[:2]:
        lko, lja = _sale_short_label(s)
        span = _sale_span_text(s)
        ko_parts.append(("%s %s" % (lko, span)).strip())
        ja_parts.append(("%s %s" % (lja, span)).strip())
    if ko_parts:
        ko = " · ".join(ko_parts)
        ja = "・".join(ja_parts)
        if len(sales) > 2:
            ko += " · 외 %d" % (len(sales) - 2)
            ja += "・他%d" % (len(sales) - 2)
        return {"ko": "🎫 " + ko, "ja": "🎫 " + ja, "source": "sales"}
    # 판매 회차는 없지만 판매 개시일(validFrom/saleStart)만 아는 경우
    start = str(ev.get("ticketSaleStart") or "")[:10] or _sale_parts(ev.get("saleStart"))[0]
    if start:
        end_md = _sale_md(ev.get("saleEnd"))
        span = ("%s~%s" % (_sale_md(start), end_md)) if end_md else ("%s~" % _sale_md(start))
        return {"ko": "🎫 판매 " + span, "ja": "🎫 販売 " + span, "source": "start"}
    return {"ko": "🎫 공식 페이지 확인", "ja": "🎫 公式ページで確認", "source": "none"}


def ticket_sale_line_html(ev: dict, now: datetime.datetime = None) -> str:
    """카드 본문 1줄 요약 바 — 판매 일정 + 당일권(워크인) 칩(+ 매진 표기)."""
    if now is None:
        now = datetime.datetime.now(JST)
    summ = ticket_sale_summary(ev, now)
    walk = str(ev.get("walkIn") or "unknown").strip().lower()
    if walk not in ("ok", "ng"):
        walk = "unknown"
    w_ko, w_ja = _WALKIN_LABEL[walk]
    sold_chip = ('<span class="sale-soldout" data-ko="매진" data-ja="完売">매진</span>'
                 if event_sold_out(ev) else "")
    return ('<div class="sale-line" data-walkin="%s">'
            '<span class="sale-sched" data-ko="%s" data-ja="%s">%s</span>'
            '<span class="sale-walkin %s" data-ko="%s" data-ja="%s">%s</span>%s'
            '</div>') % (walk, esc(summ["ko"]), esc(summ["ja"]), esc(summ["ko"]),
                          walk, esc(w_ko), esc(w_ja), esc(w_ko), sold_chip)


def render_ticket_sale_box(ev: dict, now: datetime.datetime = None) -> str:
    """「상세 · 팁」 팝업의 티켓 판매 일정·당일권(워크인) 블록. 확인된 값만 싣는다."""
    if now is None:
        now = datetime.datetime.now(JST)
    sales = _finalize_ticket_sales(ev.get("ticketSales"), now)
    walk = str(ev.get("walkIn") or "unknown").strip().lower()
    if walk not in ("ok", "ng"):
        walk = "unknown"
    rows = []
    for s in sales:
        lko = str(s.get("labelKo") or "")
        lja = str(s.get("labelJa") or "")
        if not lko or has_ja(lko) or not has_ko(lko):
            lko = _sale_short_label(s)[0]
        if not lja or has_ko(lja) or not has_ja(lja):
            lja = _sale_short_label(s)[1]
        st = str(s.get("status") or "")
        st_html = ""
        if st in _SALE_STATUS_LABEL:
            sko, sja = _SALE_STATUS_LABEL[st]
            st_html = ('<span class="sale-badge %s" data-ko="%s" data-ja="%s">%s</span>'
                       % (st, esc(sko), esc(sja), esc(sko)))
        start_t = _sale_detail_dt(s.get("start"))
        end_t = _sale_detail_dt(s.get("end"))
        if start_t and end_t:
            time_txt = "%s ~ %s" % (start_t, end_t)
        elif start_t:
            time_txt = "%s ~" % start_t
        elif end_t:
            time_txt = "~ %s" % end_t
        else:
            continue
        rows.append('<div class="sale-row"><span class="sale-row-label" data-ko="%s" data-ja="%s">%s</span>'
                    '%s<span class="sale-row-time">%s</span></div>'
                    % (esc(lko), esc(lja), esc(lko), st_html, esc(time_txt)))
    wd_ko, wd_ja = _WALKIN_DETAIL_LABEL[walk]
    note_ko = str(ev.get("walkInNoteKo") or "").strip()
    note_ja = str(ev.get("walkInNoteJa") or "").strip()
    note_html = ""
    if walk in ("ok", "ng") and (note_ko or note_ja):
        if not note_ko or has_ja(note_ko):
            note_ko = note_ja if not has_ja(note_ja) else ""
        if not note_ja or has_ko(note_ja):
            note_ja = note_ko if not has_ko(note_ko) else ""
        if note_ko and note_ja:
            note_html = ('<span class="sale-walkin-note" data-ko="근거: %s" data-ja="根拠: %s">근거: %s</span>'
                         % (esc(note_ko), esc(note_ja), esc(note_ko)))
    walkin_row = ('<div class="sale-walkin-row"><span class="sale-row-label" '
                  'data-ko="당일권(워크인)" data-ja="当日券（当日入場）">당일권(워크인)</span>'
                  '<span class="sale-walkin-val %s" data-ko="%s" data-ja="%s">%s</span>%s</div>'
                  % (walk, esc(wd_ko), esc(wd_ja), esc(wd_ko), note_html))
    notes = []
    if not rows:
        notes.append('<p class="sale-box-note" data-ko="판매 일정은 공식 페이지에서 확인해 주세요." '
                     'data-ja="販売日程は公式ページでご確認ください。">판매 일정은 공식 페이지에서 확인해 주세요.</p>')
    # 2026-12-31 세나님 지시(IMG_5586): walk=='unknown' 일 때 바로 위 walkin 행이 이미
    # '공식 확인 필요 / 公式確認要' 라고 말하므로 '당일권 여부는 공식 페이지에서…' 안내문은 뺐다.
    if event_sold_out(ev):
        # 2026-12-31: 당일권 안내는 바로 위 walkin 행이 맡으므로 '公式ページでご確認' 꼬리는 뺀다.
        notes.append('<p class="sale-box-note warn" data-ko="⚠️ 매진 표기가 있는 공연이에요." '
                     'data-ja="⚠️ 完売の表記がある公演です。">⚠️ 매진 표기가 있는 공연이에요.</p>')
    title = '<div class="sale-box-title" data-ko="🎫 티켓 판매 일정" data-ja="🎫 チケット販売日程">🎫 티켓 판매 일정</div>'
    rows_html = ('<div class="sale-rows">%s</div>' % "".join(rows)) if rows else ""
    return '<div class="sale-box" data-walkin="%s">%s%s%s%s</div>\n            ' % (
        walk, title, rows_html, walkin_row, "".join(notes))


def render_goods_box(ev: dict) -> str:
    """「상세 · 팁」 팝업의 🛍️ 물판·체키 가격 블록 — 공식 페이지 본문에서 뽑은 항목만. 없으면 빈 문자열."""
    items = [it for it in (ev.get("goodsPrices") or []) if isinstance(it, dict)]
    rows = []
    source = ""
    seen = set()
    for it in items:
        ja = str(it.get("labelJa") or "").strip()
        ko = str(it.get("labelKo") or "").strip()
        try:
            price = int(it.get("priceJpy"))
        except (TypeError, ValueError):
            continue
        if not ja or not ko or price <= 0:
            continue
        if has_ja(ko) or has_ko(ja):   # 언어 순도 가드 — KO에 일본어·JA에 한글이 남으면 버린다
            continue
        key = (ja, price)
        if key in seen:
            continue
        seen.add(key)
        url = str(it.get("sourceUrl") or "").strip()
        if not source and url.startswith("http"):
            source = url
        p_txt = "¥{:,}".format(price)
        rows.append(
            '<div class="goods-row">'
            '<span class="goods-label" data-ko="%s" data-ja="%s">%s</span>'
            '<span class="goods-price">%s</span>'
            '</div>' % (esc(ko), esc(ja), esc(ko), esc(p_txt)))
    if not rows:
        return ""
    title = ('<div class="goods-box-title" data-ko="🛍️ 물판·체키 가격" '
             'data-ja="🛍️ 物販・チェキ料金">🛍️ 물판·체키 가격</div>')
    src_link = ""
    if source:
        src_link = ('<a class="goods-src" href="%s" target="_blank" rel="noopener" '
                    'data-ko="공식 페이지 ↗" data-ja="公式ページ ↗">공식 페이지 ↗</a>' % esc(source))
    note = ('<span class="goods-note" data-ko="공식 텍스트 기준 · 현장 변동 가능" '
            'data-ja="公式テキスト基準・現地で変動あり">공식 텍스트 기준 · 현장 변동 가능</span>')
    return ('<div class="goods-box">%s<div class="goods-rows">%s</div>'
            '<div class="goods-foot">%s%s</div></div>\n            '
            % (title, "".join(rows), src_link, note))


def render_event_info(ev: dict, mini: bool = False, hide_time: bool = False) -> str:
    """티켓 상세 안 「공연 정보」 블록. 값이 없는 줄은 아예 넣지 않는다.

    모든 값은 KO/JA 표시 쌍(data-ko/data-ja)으로 싣는다 — KO에 일본어, JA에 한글이 남지 않게.
    hide_time=True: 접힌 카드 날짜 옆 시간 칩(.time-chip)이 같은 시간을 이미 보여 줄 때
    OPEN/START 줄을 빼서 같은 시간이 상단·상세에 두 번 반복되지 않게 한다(2026-12-27 세나님 지시 · IMG_5446).
    """
    rows = []

    lineup = [str(a).strip() for a in (ev.get("lineup") or []) if str(a).strip()]
    artist_chips = _artist_link_chips(ev.get("artistLinks"), mini=mini)
    if lineup or artist_chips:
        bits = []
        for i, a in enumerate(lineup):
            nm_ko, nm_ja = _lineup_pair(ev, i, a)
            if mini:
                bits.append('<span class="act-chip" %s>%s</span>'
                            % (_pair_attrs(esc(nm_ko), esc(nm_ja)), esc(nm_ko)))
            else:
                bits.append('<button type="button" class="act-chip team-link" data-team="%s" aria-haspopup="dialog" title="%s" %s>%s</button>'
                            % (esc(_team_clean(a) or a), esc(a), _pair_attrs(esc(nm_ko), esc(nm_ja)), esc(nm_ko)))
        acts_html = "".join(bits)
        if artist_chips:
            acts_html += '<span class="artist-links">%s</span>' % artist_chips
        rows.append(_ei_row("출연", "出演", acts_html))

    team_row = "" if mini else (render_team_row(ev) if "render_team_row" in globals() else "")
    if team_row:
        rows.append(team_row)

    time_val, time_ok = _time_display(ev)
    if time_ok and not hide_time:
        tv_ko, tv_ja = _pair(time_val, "time", ja=_ev_ja(ev, "timeJa"))
        rows.append(_ei_row("OPEN/START", "OPEN/START",
                            '<span %s>%s</span>' % (_pair_attrs(esc(tv_ko), esc(tv_ja)), esc(tv_ko)), "mono"))
    elif ev.get("auto") and not hide_time:
        rows.append(_ei_row("OPEN/START", "OPEN/START",
                            '<span data-ko="시간 미확인" data-ja="時間未確認">시간 미확인</span>', "muted"))

    price = (ev.get("price") or "").strip()
    if price:
        price_ja = (ev.get("price_ja") or "").strip()
        p_ko, p_ja = _pair(price, "price", ja=price_ja or None)
        rows.append(_ei_row("요금", "料金",
                            '<span %s>%s</span>' % (_pair_attrs(esc(p_ko), esc(p_ja)), esc(p_ko))))

    # 2026-12-31 세나님 지시(IMG_5586 vol.629): 会場 이름·Googleマップ 칩은 카드 상단(meta-grid)에
    # 이미 보인다. 상세의 会場 줄에서 같은 会場+Googleマップ 버튼을 또 그리지 않는다(전 카드 중복 정리).
    # 상세 会場 줄은 주소·메모처럼 상단에 없는 정보가 있을 때만 싣는다.
    v = venue_info(ev.get("venue"))
    if v and (v.get("address") or v.get("note_ko") or v.get("note_ja")):
        venue_raw = ev.get("venue") or ""
        venue_ko, venue_ja = _pair(venue_raw, "venue", ja=v.get("name_ja") or _ev_ja(ev, "venueJa") or venue_raw)
        venue_bits = '<span %s>%s</span>' % (_pair_attrs(esc(venue_ko), esc(venue_ja)), esc(venue_ko))
        if v.get("address"):
            addr_ko = ja_to_ko(v["address"])
            addr_ja = v.get("address_ja") or v["address"]
            venue_bits += '<span class="ei-sub" %s>%s</span>' % (_pair_attrs(esc(addr_ko), esc(addr_ja)), esc(addr_ko))
        note = v.get("note_ko") or v.get("note_ja") or ""
        if note:
            note_ko, note_ja = _pair(note, ja=v.get("note_ja") or note)
            venue_bits += '<span class="ei-sub" %s>%s</span>' % (_pair_attrs(esc(note_ko), esc(note_ja)), esc(note_ko))
        rows.append(_ei_row("회장", "会場", venue_bits))

    if v and (v.get("access_ko") or v.get("access_ja")):
        access_ko_raw = "・".join(x for x in ((v.get("nearest_ko") or "").strip(), (v.get("access_ko") or "").strip()) if x)
        access_ja = "・".join(x for x in ((v.get("nearest_ja") or "").strip(), (v.get("access_ja") or "").strip()) if x)
        access_ko = ja_to_ko(access_ko_raw)
        rows.append(_ei_row("가까운 역", "最寄駅",
                            '<span %s>%s</span>' % (_pair_attrs(esc(access_ko), esc(access_ja)), esc(access_ko))))
    elif ev.get("station"):
        st_ko, st_ja = _pair(ev["station"])
        rows.append(_ei_row("가까운 역", "最寄駅", '<span %s>%s</span>' % (_pair_attrs(esc(st_ko), esc(st_ja)), esc(st_ko))))

    ticket_chips = "".join(_info_chip(l.get("label") or "티켓", l.get("url"), "ticket-chip")
                           for l in (ev.get("ticketLinks") or [])
                           if isinstance(l, dict) and str(l.get("url") or "").startswith("http"))
    # 2026-12-31 세나님 지시(IMG_5586): 비미니 카드는 상세 하단 공식 링크 버튼(official-link)이
    # 같은 detailUrl 을 이미 맡는다 — 여기서 detailUrl 폴백 칩을 또 만들지 않는다(중복 정리).
    # 미니앱은 official-link 버튼이 없어 기존처럼 폴백 칩을 둔다.
    if not ticket_chips and ev.get("detailUrl") and mini:
        ticket_chips = _info_chip("공식 페이지", ev.get("detailUrl"), "ticket-chip")
    if ticket_chips:
        rows.append(_ei_row("티켓", "チケット", ticket_chips))

    if not rows:
        return ""
    return '<div class="event-info">%s</div>\n            ' % "".join(rows)


# --------------------------------------------------------------------------- affiliate strips

# 공연 카드 사이에 끼워 넣는 인라인 제휴 스트립 3종. 미니앱(idol-stay)의 검증된
# Travelpayouts 링크 7종을 그대로 쓴다(marker=810526 · sub_id=idol-stay).
AFF_STRIPS = {
    "train": {
        "after": 4,
        "title_ko": "🚄 간사이공항 → 시내 특급열차",
        "title_ja": "🚄 関空 → 市内 空港特急",
        "note_ko": "제휴 링크 예약 시 일정 수수료를 제공받습니다.",
        "note_ja": "提携リンク経由のご予約で報酬を受け取る場合があります。",
        # (key, cls, KO 라벨, KO URL, JA URL) — JA 모드는 같은 상품의 /ja/ 페이지로 보낸다.
        "links": (
            ("rapit", "", "Klook 라피트 (공항→난바)",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fko%2Factivity%2F599-kansai-airport-namba-train-ticket-osaka%2F",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fja%2Fdestination%2Fc29-osaka%2F4-transport%2F"),
            ("haruka", "", "Klook 하루카 (공항→오사카)",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fko%2Fjapan-rail%2Fkansai-airport-station%2F29-osaka%2F",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fja%2Fjapan-rail%2Fkansai-airport-station%2F29-osaka%2F"),
        ),
    },
    "esim": {
        "after": 10,
        "title_ko": "📶 공연장 데이터 걱정 끝 · 일본 eSIM",
        "title_ja": "📶 会場でも快適 · 日本eSIM",
        "note_ko": "제휴 링크 구매 시 일정 수수료를 제공받습니다.",
        "note_ja": "提携リンク経由のご購入で報酬を受け取る場合があります。",
        "links": (
            ("airalo", "esim", "Airalo 일본 eSIM",
             "https://airalo.tpx.lu/uiZa2jXY?u=https%3A%2F%2Fwww.airalo.com%2Fko%2Fjapan-esim",
             "https://airalo.tpx.lu/uiZa2jXY?u=https%3A%2F%2Fwww.airalo.com%2Fja%2Fjapan-esim"),
            ("yesim", "yesim", "Yesim 일본 eSIM",
             "https://yesim.tpx.lu/kVoUK8R2?u=https%3A%2F%2Fyesim.tech%2Fko%2Fcountry%2Fjapan%2F",
             "https://yesim.tpx.lu/kVoUK8R2?u=https%3A%2F%2Fyesim.tech%2Fja%2Fcountry%2Fjapan%2F"),
        ),
    },
    "hotel": {
        "after": 18,
        "title_ko": "🏨 숙소 마감됐을 때 · 호텔 & 패스",
        "title_ja": "🏨 満室時の予備プラン · ホテル＆パス",
        "note_ko": "제휴 링크 예약 시 일정 수수료를 제공받습니다.",
        "note_ja": "提携リンク経由のご予約で報酬を受け取る場合があります。",
        "links": (
            ("ohotel", "", "Klook 오사카 호텔",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fko%2Fdestination%2Fc29-osaka%2F3-hotel%2F",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fja%2Fdestination%2Fc29-osaka%2F3-hotel%2F"),
            ("thotel", "", "Klook 도쿄 호텔",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fko%2Fdestination%2Fc28-tokyo%2F3-hotel%2F",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fja%2Fdestination%2Fc28-tokyo%2F3-hotel%2F"),
            ("otrans", "", "Klook 오사카 교통·패스",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fko%2Fdestination%2Fc29-osaka%2F4-transport%2F",
             "https://tp.media/r?campaign_id=137&marker=810526&p=4110&sub_id=idol-stay&trs=605563&u=https%3A%2F%2Fwww.klook.com%2Fja%2Fdestination%2Fc29-osaka%2F4-transport%2F"),
        ),
    },
}
AFF_STRIP_AFTER = {spec["after"]: key for key, spec in AFF_STRIPS.items()}


def render_aff_strip(kind: str) -> str:
    """공연 카드 사이에 끼우는 인라인 제휴 스트립. 제목·PR·고지·버튼 모두 KO↔JA 전환 대상.

    링크는 새 창(target=_blank · rel="sponsored nofollow noopener noreferrer")으로 열고,
    JA 모드에서는 같은 상품의 /ja/ 페이지(data-ja-href)로 보낸다(applyLang 이 href 를 바꾼다).
    """
    spec = AFF_STRIPS[kind]
    links = "\n".join(
        '          <a class="aff-btn%s" data-aff="%s" href="%s" data-ko-href="%s" data-ja-href="%s" '
        'target="_blank" rel="sponsored nofollow noopener noreferrer">%s</a>'
        % ((" " + cls) if cls else "", key, href_ko, href_ko, href_ja, esc(label))
        for key, cls, label, href_ko, href_ja in spec["links"]
    )
    return (
        '      <aside class="aff-inline" data-aff-strip="%s" aria-label="%s" '
        'data-aria-ko="%s" data-aria-ja="%s">\n'
        '        <div class="aff-inline-head">\n'
        '          <p class="aff-inline-title" data-ko="%s" data-ja="%s">%s</p>\n'
        '          <span class="aff-inline-pr" data-ko="제휴 링크" data-ja="PR">제휴 링크</span>\n'
        '        </div>\n'
        '        <div class="aff-grid">\n%s\n        </div>\n'
        '        <p class="aff-inline-note" data-ko="%s" data-ja="%s">%s</p>\n'
        '      </aside>'
    ) % (kind, esc(spec["title_ko"]), esc(spec["title_ko"]), esc(spec["title_ja"]),
         esc(spec["title_ko"]), esc(spec["title_ja"]), esc(spec["title_ko"]),
         links,
         esc(spec["note_ko"]), esc(spec["note_ja"]), esc(spec["note_ko"]))


def render_nook_status(ev: dict, av: dict, today: datetime.date, mini: bool = False) -> str:
    """카드 안 빈방 안내 블록. 난바 연계(오사카) 일정이 아니면 빈 문자열.

    미니앱(mini=True)은 고유 링크 100개 상한 때문에 방을 링크 대신 칩으로 보여 준다.
    만실·확인 범위 밖일 때는 안내문 바로 아래에 실제 Airbnb 주변 숙소 검색 버튼
    (.nook-search-btn — KO airbnb.co.kr / JA airbnb.jp 분기)을 함께 붙인다.
    """
    status = av["status"]
    if status not in ("open", "full", "unknown"):
        return ""
    ci = datetime.date.fromisoformat(av["stay"]["checkin"])
    co = datetime.date.fromisoformat(av["stay"]["checkout"])
    span = "%s~%s" % (md(ci), md(co))
    if status == "open":
        if mini:
            chips = " ".join('<span class="mini-room-chip">%s</span>' % esc(r["label"]) for r in av["freeRooms"])
        else:
            chips = " ".join(
                '<a class="mini-room-link" %s target="_blank" rel="noopener noreferrer">%s</a>' % (_airbnb_href_attrs(r["bookingUrl"]), esc(r["label"]))
                for r in av["freeRooms"]
            )
        return ('<div class="nook-status open-room"><strong>라이브 이벤트 주변 추천 숙소 가능 %d실 (%s):</strong>'
                '<div class="mini-room-list">%s</div></div>' % (av["freeCount"], esc(span), chips))
    search_btn = "" if mini else _nook_search_btn(av)
    search_html = ("\n            " + search_btn) if search_btn else ""
    # 버튼이 실제로 붙을 때만 안내문에 버튼을 언급한다(미니앱은 링크 상한 때문에 버튼 없음).
    tail = " 아래 버튼에서 주변 숙소를 검색하실 수 있습니다." if search_btn else ""
    if status == "full":
        return ('<div class="nook-status full-room">라이브 이벤트 주변 추천 숙소는 해당 날짜(%s)에 예약이 마감되었습니다.%s</div>%s'
                % (esc(span), tail, search_html))
    return ('<div class="nook-status unknown-room">라이브 이벤트 주변 추천 숙소 빈방은 아직 확인 범위 밖입니다(%s).%s</div>%s'
            % (esc(span), tail, search_html))


def _airbnb_href_attrs(url: str) -> str:
    """Airbnb 검색 앵커 href — KO(airbnb.co.kr) 기본 + JA 모드용 data-ja-href(airbnb.jp)."""
    ko = esc(url)
    ja = esc(airbnb_ja_url(url))
    return 'href="%s" data-ko-href="%s" data-ja-href="%s"' % (ko, ko, ja)


def _airbnb_new_tab() -> str:
    """Airbnb 링크는 새 탭으로 — 지금 보던 공연 목록을 덮어쓰지 않는다(T-364 P1)."""
    return ' target="_blank" rel="noopener noreferrer"'


def _nook_search_btn(av: dict) -> str:
    """満室·확인 범위 밖 안내박스 바로 아래에 붙는 주변 숙소 검색(Airbnb) 버튼.

    - KO href=airbnb.co.kr / JA data-ja-href=airbnb.jp (applyLang 이 전환)
    - 라벨은 data-ko/data-ja 로 KO·JA 전환.
    - 안내박스(.nook-status) 안쪽에 넣지 않는 이유: applyLang 의 .nook-status innerHTML
      복원이 href 를 KO 로 되돌려 KO↔JA 왕복 시 링크가 어긋난다. 그래서 바로 아래 형제로 둔다.
    """
    url = str(av.get("nearbySearchUrl") or "").strip()
    if not url.startswith(("https://", "http://")):
        return ""
    return ('<a class="nook-search-btn" %s%s data-ko="주변 숙소 검색" data-ja="周辺の宿を検索">주변 숙소 검색</a>'
            % (_airbnb_href_attrs(url), _airbnb_new_tab()))


# --------------------------------------------------------------------------- 공연 카드 공유 시트(☆ 옆 ↗)
# 카드의 X 공유는 하단 중복 버튼 없이 이 공유 시트 안의 'X 공유'(id=share-x) 하나만 쓴다.
# 시트 안 X 링크(text·url·해시태그·@oshiste_jp)는 템플릿 JS(buildCardShare)가 그때그때 만든다.

def share_button_html(eid: str) -> str:
    """공연 카드 오른쪽 위 ☆ 옆 공유 버튼 — 누르면 작은 공유 시트(공유하기·링크 복사·X 공유)가 열린다.

    버튼 자체에는 언어별 aria-label(data-aria-ko / data-aria-ja)만 둔다 — data-ko/data-ja 를 붙이면
    applyLang 의 textContent 치환이 안쪽 SVG 아이콘을 지우므로 아이콘은 그대로 둔다.
    """
    return ('<button class="share-btn" type="button" data-share="%s" aria-label="공연 공유하기" '
            'data-aria-ko="공연 공유하기" data-aria-ja="公演をシェア">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
            '<path d="M12 15V3"></path><path d="M8 7l4-4 4 4"></path>'
            '<path d="M5 12v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"></path></svg></button>' % esc(eid))


def render_actions(ev: dict, av: dict, today: datetime.date, mini: bool = False) -> str:
    eid = esc(ev["id"])
    nights = av["stay"]["nights"]
    nearby_raw = av["nearbySearchUrl"]
    nearby_attrs = _airbnb_href_attrs(nearby_raw)
    new_tab = _airbnb_new_tab()
    detail = '<button class="btn-detail" type="button" data-toggle="%s">상세 · 팁</button>' % eid
    if _is_korea_event(ev):
        # 🇰🇷 서울·부산 K-POP 은 난바 숙소 빈방 연계 대상(na)이 아니다 —
        # 누쿠하우스 빈방 블록 대신 공식 티켓 버튼과 그 도시(서울/부산) Airbnb 검색 버튼만 둔다.
        parts = [detail]
        ticket_url = korea_ticket_url(ev)
        if ticket_url:
            parts.append('            <a class="btn-ticket" href="%s" target="_blank" rel="noopener noreferrer" '
                         'data-ko="🎫 티켓 예매" data-ja="🎫 チケット予約">🎫 티켓 예매</a>' % esc(ticket_url))
        parts.append('            <a class="btn-airbnb" %s%s>에어비앤비 (%d박)</a>' % (nearby_attrs, new_tab, nights))
        return "\n".join(parts)
    status = av["status"]
    if status == "open":
        if mini:
            # 미니앱은 링크 100개 상한 때문에 '주변 검색' 링크를 생략한다.
            return (detail + "\n"
                    '            <a class="btn-airbnb nook-direct" href="%s"%s>★ 라이브 이벤트 주변 추천 숙소 (%d실 가능)</a>'
                    % (esc(av["bookingUrl"]), new_tab, av["freeCount"]))
        # 누쿠하우스 객실 직링크(예약 URL)도 일반 Airbnb 버튼처럼 JA 모드에서는 airbnb.jp 로 간다.
        nook_attrs = _airbnb_href_attrs(av["bookingUrl"])
        return (detail + "\n"
                '            <a class="btn-airbnb nook-direct" %s%s>★ 라이브 이벤트 주변 추천 숙소 (%d실 가능)</a>\n'
                '            <a class="btn-airbnb sub-search" %s%s>주변 검색</a>'
                % (nook_attrs, new_tab, av["freeCount"], nearby_attrs, new_tab))
    if status == "full":
        return (detail + "\n"
                '            <span class="btn-airbnb full-badge">라이브 이벤트 주변 추천 숙소 마감</span>\n'
                '            <a class="btn-airbnb" %s%s>에어비앤비 (%d박)</a>' % (nearby_attrs, new_tab, nights))
    return (detail + "\n"
            '            <a class="btn-airbnb" %s%s>에어비앤비 (%d박)</a>' % (nearby_attrs, new_tab, nights))


def date_label_html(label: str) -> str:
    """날짜 라벨을 구간별 nowrap 스팬으로 감싼다.

    '2026.12.31(목)–1.1(금)' 처럼 범위가 길면 좁은 칸에서 '(금)'만 외롭게
    다음 줄로 떨어지던 문제를 막고, 줄바꿈은 '–' 앞뒤에서만 일어나게 한다.
    """
    s = "" if label is None else str(label)
    parts = s.split("–", 1)
    if len(parts) == 2:
        return ('<span class="nw">%s</span><span class="nw">–%s</span>'
                % (esc(parts[0]), esc(parts[1])))
    return '<span class="nw">%s</span>' % esc(s)


_CLOCK_TEXT_RE = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")


def render_time_chip_html(time_ko: str, time_ja: str) -> str:
    """접힌 카드 날짜 옆 시간 칩 — 시각(HH:MM)이 든 시간 문구만 싣는다(상세를 펼치지 않아도 보이게).

    예: 'START 10:15' · 'OPEN 10:30 / START 11:00' · '11:00–21:00' · '토 17:00 / 일 16:00'
    '공식 스케줄 확인' 같은 안내 문구·빈 값에는 칩을 띄우지 않는다.
    """
    ko = str(time_ko or "").strip()
    ja = str(time_ja or "").strip()
    if not (_CLOCK_TEXT_RE.search(ko) or _CLOCK_TEXT_RE.search(ja)):
        return ""
    if not ko:
        ko = ja
    if not ja:
        ja = ko
    return ('<span class="time-chip" data-ko="%s" data-ja="%s">%s</span>'
            % (esc(ko), esc(ja), esc(ko)))


def _render_night_chip(ev: dict) -> str:
    """자정 넘김 공연 날짜 옆 작은 칩 — '🌙 1/1 03:30 종료' / '🌙 1/1 3:30 終了'.

    실제 종료 시각(oshiste_event_end)이 종료일(data-end) 다음 날로 넘어가는 단발 공연에만 붙인다.
    """
    start_s = str(ev.get("start") or "").strip()[:10]
    end_s = str(ev.get("end") or start_s).strip()[:10] or start_s
    if not start_s or end_s != start_s:
        return ""
    dt = oshiste_event_end.effective_end_dt(ev)
    if dt is None or dt.date().isoformat() <= end_s:
        return ""
    ko = "🌙 %d/%d %02d:%02d 종료" % (dt.month, dt.day, dt.hour, dt.minute)
    ja = "🌙 %d/%d %d:%02d 終了" % (dt.month, dt.day, dt.hour, dt.minute)
    return '<span class="night-chip" data-ko="%s" data-ja="%s">%s</span>' % (esc(ko), esc(ja), esc(ko))


# --------------------------------------------------------------------------- 캘린더 저장 (카드별 .ics 데이터)

_ICS_DEFAULT_MINUTES = 120
_ICS_HHMM_EXACT = re.compile(r"^(\d{1,2}):(\d{2})$")
_ICS_HHMM_FIND = re.compile(r"(?<!\d)(\d{1,2}):(\d{2})(?!\d)")
_ICS_START_MARK = re.compile(r"(?:START|開演(?:時間)?)\s*[:：]?\s*(\d{1,2}):(\d{2})", re.I)
_ICS_RANGE_SRC = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*[–—〜~-]\s*(\d{1,2}):(\d{2})\s*$")


def _ics_clock(h, m):
    # 라이브하우스 표기처럼 자정을 넘기는 시각(25:45·26:30 = 다음 날 01:45·02:30)도 허용한다.
    h, m = int(h), int(m)
    if h > 47 or m > 59:
        return None
    return "%02d:%02d" % (h, m)


def _ics_minutes(clock: str) -> int:
    h, m = [int(x) for x in clock.split(":")]
    return h * 60 + m


def _ics_add_clock(clock: str, minutes: int) -> str:
    total = _ics_minutes(clock) + minutes
    return "%02d:%02d" % (total // 60, total % 60)


_ICS_END_MARK = re.compile(r"(?:CLOSE|END|終演(?:予定|時刻|時間)?|終了(?:予定|時刻|時間)?)\s*[:：]?\s*(\d{1,2}):(\d{2})", re.I)


def _explicit_end_clock(ev: dict) -> str:
    """데이터에 종료 시각이 직접 적힌 경우에만 'HH:MM' (없으면 "").

    기본 2시간 가정(_ICS_DEFAULT_MINUTES)과 달리, JSON-LD endDate 에 시각을 넣어도 되는 근거다.
    - endTime·closeTime 필드
    - 'CLOSE HH:MM' · '終演 HH:MM' · 'END HH:MM' 표기
    - 'HH:MM~HH:MM' 범위 표기
    실제 계산은 oshiste_event_end.explicit_end_clock (프론트 eventEndMs 와 같은 규칙) 이 단일 출처.
    """
    return oshiste_event_end.explicit_end_clock(ev)


def ics_clock_range(ev: dict):
    """공연 이벤트 → (시작 'HH:MM', 끝 'HH:MM' 또는 None, 종일 여부).

    시작은 startTime → openTime → time/timeText 순으로 찾는다. 시간 단서가 없으면
    (날짜만 있는 전시·'공식 안내 확인' 등) 종일로 처리한다. 끝 시각이 없으면 기본 2시간.
    """
    for key in ("startTime", "openTime"):
        m = _ICS_HHMM_EXACT.match(str(ev.get(key) or "").strip())
        if m:
            start = _ics_clock(m.group(1), m.group(2))
            if start:
                src = " ".join(x for x in (str(ev.get("timeText") or "").strip(),
                                            str(ev.get("time") or "").strip()) if x)
                starts = [c for c in (_ics_clock(mm.group(1), mm.group(2))
                                      for mm in _ICS_START_MARK.finditer(src)) if c]
                end = _ics_add_clock(starts[-1], _ICS_DEFAULT_MINUTES) if len(starts) >= 2 else None
                return start, end, False
    src = str(ev.get("timeText") or "").strip() or str(ev.get("time") or "").strip()
    if not src:
        return None, None, True
    starts = [c for c in (_ics_clock(mm.group(1), mm.group(2))
                          for mm in _ICS_START_MARK.finditer(src)) if c]
    if starts:
        end = _ics_add_clock(starts[-1], _ICS_DEFAULT_MINUTES) if len(starts) >= 2 else None
        return starts[0], end, False
    times = [c for c in (_ics_clock(mm.group(1), mm.group(2))
                         for mm in _ICS_HHMM_FIND.finditer(src)) if c]
    if not times:
        return None, None, True
    rng = _ICS_RANGE_SRC.match(src)
    if rng:
        a = _ics_clock(rng.group(1), rng.group(2))
        b = _ics_clock(rng.group(3), rng.group(4))
        if a and b and _ics_minutes(b) > _ics_minutes(a):
            return a, b, False
    if len(times) >= 2:
        return times[0], _ics_add_clock(times[-1], _ICS_DEFAULT_MINUTES), False
    return times[0], None, False


def ics_schedule(ev: dict) -> dict:
    """이벤트 날짜·시간 → RFC 5545 DTSTART/DTEND 값.

    - 시각 정보가 있으면 Asia/Tokyo 시각을 UTC(…Z)로 적는다. 끝 시각은 기본 2시간 뒤.
    - 날짜만 있는 공연은 VALUE=DATE 종일 이벤트(DTEND = 마지막 날 다음 날 — RFC 5545 종일 규약).
    - 여러 날 공연(start < end)은 시각이 있어도 종일(DATE) 범위로 적는다. 첫날 시작~막날
      종료를 시각 하나로 이으면 중간 날짜·회차 시간이 틀린 일정이 되기 때문이다(회차별 시간은
      설명의 시간 줄을 본다).
    """
    try:
        start = datetime.date.fromisoformat(str(ev.get("start") or ""))
        end = datetime.date.fromisoformat(str(ev.get("end") or ev.get("start") or ""))
    except ValueError:
        return {"allday": True, "dtstart": "", "dtend": ""}
    if end < start:
        end = start
    if end > start:
        return {"allday": True,
                "dtstart": start.strftime("%Y%m%d"),
                "dtend": (end + datetime.timedelta(days=1)).strftime("%Y%m%d")}
    st, en, allday = ics_clock_range(ev)
    if allday or not st:
        return {"allday": True,
                "dtstart": start.strftime("%Y%m%d"),
                "dtend": (end + datetime.timedelta(days=1)).strftime("%Y%m%d")}

    def to_utc(day, clock):
        h, mi = [int(x) for x in clock.split(":")]
        base = datetime.datetime(day.year, day.month, day.day, tzinfo=JST)
        return (base + datetime.timedelta(hours=h, minutes=mi)).astimezone(datetime.timezone.utc)

    if _explicit_end_clock(ev):
        # timeText·time·endTime 에 명시된 종료 시각(CLOSE 27:30 · END 18:30 등)을 캘린더 종료에도 우선 반영한다.
        en = _explicit_end_clock(ev)
    ds = to_utc(start, st)
    de = to_utc(end, en) if en else (to_utc(end, st) + datetime.timedelta(minutes=_ICS_DEFAULT_MINUTES))
    if de <= ds:
        de = ds + datetime.timedelta(minutes=_ICS_DEFAULT_MINUTES)
    return {"allday": False,
            "dtstart": ds.strftime("%Y%m%dT%H%M%SZ"),
            "dtend": de.strftime("%Y%m%dT%H%M%SZ")}


def _ics_join_summary(artist: str, tour: str) -> str:
    a = (artist or "").strip()
    t = (tour or "").strip()
    if a and t and t not in a:
        return "%s — %s" % (a, t)
    return a or t


def _ics_localized(ev: dict) -> dict:
    """캘린더 SUMMARY·LOCATION·DESCRIPTION 용 KO/JA 문자열 쌍.

    KO 는 한국어 표기만, JA 는 일본어 표기만 담는다(_pair 표시 레이어 경유).
    DESCRIPTION 에는 공연·회장·출연진·시간·Google Maps 링크를 넣는다.
    """
    a_ko, a_ja = _pair(ev.get("artist") or "", "artist", ja=_ev_ja(ev, "artistJa"))
    t_ko, t_ja = _pair(ev.get("tour") or "", "tour", ja=_ev_ja(ev, "tourJa"))
    if ev.get("auto"):
        # 자동 수집 카드의 내부 출처 문구(포털·라이브하우스 자동 수집)는 캘린더 제목·설명에도 넣지 않는다.
        t_ko, t_ja = "", ""
    venue_raw = ev.get("venue") or ""
    vinfo = venue_info(venue_raw)
    v_ko, v_ja = _pair(venue_raw, "venue", ja=(vinfo.get("name_ja") if vinfo else None) or _ev_ja(ev, "venueJa"))
    tm_ko, tm_ja = _pair(ev.get("time") or "", "time", ja=_ev_ja(ev, "timeJa"))
    map_url = venue_map_url(venue_raw, ev.get("region"), ev.get("city") or "",
                            ev.get("venueQuery") or "") or ""
    l_ko, l_ja = [], []
    for i, a in enumerate(ev.get("lineup") or []):
        s = str(a).strip()
        if not s:
            continue
        k, j = _lineup_pair(ev, i, s)
        if k:
            l_ko.append(k)
        if j:
            l_ja.append(j)
    title_ko = _ics_join_summary(a_ko, t_ko)
    title_ja = _ics_join_summary(a_ja, t_ja)
    # ⏳ 캘린더 메모 — 추정값을 사실처럼 적지 않게 ICS 설명에 알린다.
    #   · 여러 날 공연(start < end): 종일 일정 범위로 적는다(ics_schedule).
    #   · 시간이 있는데 종료 시각이 데이터에 없으면 기본 2시간(+120분) 추정임을 밝힌다.
    start_iso = str(ev.get("start") or "")[:10]
    end_iso = str(ev.get("end") or start_iso)[:10]
    multi_day = bool(start_iso and end_iso and end_iso != start_iso)
    st_clk, _en_clk, clock_allday = ics_clock_range(ev)
    timed = bool(st_clk) and not clock_allday
    note_ko, note_ja = [], []
    if multi_day:
        note_ko.append("📅 여러 날 공연 — 첫날~마지막 날 종일 일정으로 표시 (회차별 시간은 공연 상세 확인)")
        note_ja.append("📅 複数日公演 — 初日から最終日まで終日予定で表示（各回の時間は公演詳細でご確認ください）")
    if timed and not multi_day and not _explicit_end_clock(ev):
        note_ko.append("⏳ 종료 시각 미정(임시 2시간) — 공식 안내 확인")
        note_ja.append("⏳ 終了時刻未定（仮2時間）— 公式案内確認")

    def desc(labels, summary, venue, members, time_txt, notes=()):
        lines = []
        if summary:
            lines.append("%s: %s" % (labels["show"], summary))
        if venue:
            lines.append("%s: %s" % (labels["venue"], venue))
        if members:
            lines.append("%s: %s" % (labels["acts"], ", ".join(members)))
        if time_txt:
            lines.append("%s: %s" % (labels["time"], time_txt))
        if map_url:
            lines.append("%s: %s" % (labels["map"], map_url))
        lines.extend(notes)
        return "\n".join(lines)

    ko_labels = {"show": "🎤 공연", "venue": "📍 회장", "acts": "👥 출연", "time": "🕒 시간", "map": "🔗 지도"}
    ja_labels = {"show": "🎤 公演", "venue": "📍 会場", "acts": "👥 出演", "time": "🕒 時間", "map": "🔗 地図"}
    return {
        "title_ko": title_ko, "title_ja": title_ja,
        "loc_ko": v_ko, "loc_ja": v_ja,
        "desc_ko": desc(ko_labels, title_ko, v_ko, l_ko, tm_ko, note_ko),
        "desc_ja": desc(ja_labels, title_ja, v_ja, l_ja, tm_ja, note_ja),
    }


def _ics_attr(value) -> str:
    """data-* 속성용 이스케이프 — 줄바꿈은 &#10; 로 (HTML 속성 안에서도 줄바꿈 보존)."""
    return esc(value).replace("\r\n", "\n").replace("\r", "\n").replace("\n", "&#10;")


def ics_card_attrs(ev: dict) -> dict:
    """카드 article 에 붙일 캘린더 저장용 data-* 값."""
    sched = ics_schedule(ev)
    tx = _ics_localized(ev)
    return {
        "ics_start": sched["dtstart"],
        "ics_end": sched["dtend"],
        "ics_allday": "1" if sched["allday"] else "0",
        "ics_title_ko": _ics_attr(tx["title_ko"]),
        "ics_title_ja": _ics_attr(tx["title_ja"]),
        "ics_loc_ko": _ics_attr(tx["loc_ko"]),
        "ics_loc_ja": _ics_attr(tx["loc_ja"]),
        "ics_desc_ko": _ics_attr(tx["desc_ko"]),
        "ics_desc_ja": _ics_attr(tx["desc_ja"]),
    }


def render_card(ev: dict, av: dict, today: datetime.date, mini: bool = False,
                now: datetime.datetime = None) -> str:
    sale_now = now or datetime.datetime.now(JST)
    eid = esc(ev["id"])
    cat = esc(ev["cat"])
    cat_label = esc(ev.get("catLabel") or CAT_LABEL.get(ev["cat"], ev["cat"]))
    dd_label, dd_class = dday_of(ev, today)
    nook_pill = '\n              <span class="nook-pill">난바 연계</span>' if ev.get("nook") else ""
    overlap_pill = '\n              <span class="overlap-pill">🔥 동시 개최</span>' if ev.get("overlapNote") else ""
    is_auto = bool(ev.get("auto"))
    # 2026-12-27 세나님 지시: 카드 상단 '자동 수집 / 自動収集' 배지는 화면에 싣지 않는다.
    # data-auto 속성·auto 플래그·'엄선만' 필터·수집 메타데이터는 그대로 유지한다(배지 표시만 제거).
    auto_pill = ""
    is_user = bool(ev.get("user"))
    user_pill = ('\n              <span class="fan-pill" data-ko="팬 제보" data-ja="ファン情報">팬 제보</span>'
                 if is_user else "")
    fan_badge = ""
    if is_user and ev.get("fanBadge"):
        fan_badge = ('\n              <span class="vbadge %s" title="공식 X 게시물로 확인됨 / 公式Xの投稿で確認済み">%s ✓</span>'
                     % ("honnin" if ev["fanBadge"] == "本人" else "official", esc(str(ev["fanBadge"]))))
    kw_kw = has_idol_keyword(ev)
    kw_pill = ('\n              <span class="kw-pill" data-ko="🎤 아이돌계" data-ja="🎤 アイドル系">🎤 아이돌계</span>'
               if (kw_kw and not mini) else "")
    time_ko, time_ja = _pair(ev.get("time") or "", "time", ja=_ev_ja(ev, "timeJa"))
    time_chip = render_time_chip_html(time_ko, time_ja)
    # 접힌 카드 날짜 옆 시간 칩(.time-chip)이 같은 시간을 이미 보여 주면
    # 상세의 OPEN/START 줄과 하단 메모의 '시간:' 줄을 빼서 같은 시간이 3번 반복되지 않게 한다.
    _time_disp, _ = _time_display(ev)
    _chip_hides_detail = (bool(time_chip)
                          and " ".join(str(_time_disp or "").split()) == " ".join(str(time_ko or "").split()))
    event_info = render_event_info(ev, mini=mini, hide_time=_chip_hides_detail)
    info_pill = ('\n              <span class="info-pill" data-ko="ℹ️ 상세" data-ja="ℹ️ 詳細">ℹ️ 상세</span>'
                 if event_info else "")
    official_link = ""
    if ev.get("detailUrl") and not mini:
        if is_user:
            official_link = ('<a class="official-link" href="%s" target="_blank" rel="noopener" '
                             'data-ko="🔗 출처(공식) 링크에서 확인" data-ja="🔗 出典（公式）リンクで確認">'
                             '🔗 출처(공식) 링크에서 확인</a>\n            ' % esc(ev["detailUrl"]))
        else:
            official_link = ('<a class="official-link" href="%s" target="_blank" rel="noopener" '
                             'data-ko="🔗 공식 스케줄 페이지에서 확인" data-ja="🔗 公式スケジュールページで確認">'
                             '🔗 공식 스케줄 페이지에서 확인</a>\n            ' % esc(ev["detailUrl"]))

    overlap_box = ""
    if ev.get("overlapNote"):
        on_ko, on_ja = _pair(ev["overlapNote"], "overlapNote")
        ob_ko = '🔥 <strong>같은 날 동시 개최 · 수요 집중:</strong> %s' % esc(on_ko)
        ob_ja = '🔥 <strong>同日開催・需要集中：</strong> %s' % esc(on_ja)
        overlap_box = ('<div class="overlap-box" %s>%s</div>\n            '
                       % (_html_attrs(ob_ko, ob_ja), ob_ko))

    # 자동 수집·팬 제보 카드의 출처 설명·일반론 박스(라이브 이벤트 주변 추천 숙소·이동 포인트)는 싣지 않는다.
    # 손으로 고른 일정의 이동 포인트 팁만 그대로 유지한다.
    tip_title = ev.get("tipTitle")
    tip_text = ev.get("tip")
    if is_auto or is_user:
        tip_box = ""
    elif tip_title:
        tt_ko, tt_ja = _pair(tip_title, "tipTitle")
        if tip_text:
            tp_ko, tp_ja = _pair(tip_text, "tip")
            tip_inner = '<div %s>%s</div>' % (_pair_attrs(esc(tp_ko), esc(tp_ja)), esc(tp_ko))
        else:
            tip_inner = ""
        tip_box = ('<div class="access-box namba">\n'
                   '              <div class="access-title" %s>%s</div>\n'
                   '              %s\n'
                   '            </div>\n            ' % (_pair_attrs(esc(tt_ko), esc(tt_ja)), esc(tt_ko), tip_inner))
    elif tip_text:
        tp_ko, tp_ja = _pair(tip_text, "tip")
        tip_box = ('<div class="access-box">\n'
                   '              <div %s>%s</div>\n'
                   '            </div>\n            ' % (_pair_attrs(esc(tp_ko), esc(tp_ja)), esc(tp_ko)))
    else:
        tip_box = ""

    nook_status = render_nook_status(ev, av, today, mini=mini)
    if nook_status:
        nook_status += "\n            "

    ci = datetime.date.fromisoformat(av["stay"]["checkin"])
    co = datetime.date.fromisoformat(av["stay"]["checkout"])
    nights = av["stay"]["nights"]
    stay_ko = "%s → %s (%d박, 성인 2명 기본)" % (ci.isoformat(), co.isoformat(), nights)
    stay_ja = "%s → %s（%d泊・大人2名基本）" % (ci.isoformat(), co.isoformat(), nights)
    # 2027-01-01 IMG_5624 — 상세 모달에서 `基本）` 두 글자만 다음 줄에 떨어지지 않게
    #   괄호 짝 통째로 <span class="nw">(white-space: nowrap)</span> 로 묶는다.
    #   (data-ko-html / data-ja-html 로 innerHTML 적용 — landing.js applyLang)
    stay_ko_html = '%s <span class="nw">%s</span>' % (esc("%s → %s" % (ci.isoformat(), co.isoformat())), esc("(%d박, 성인 2명 기본)" % nights))
    stay_ja_html = '%s<span class="nw">%s</span>' % (esc("%s → %s" % (ci.isoformat(), co.isoformat())), esc("（%d泊・大人2名基本）" % nights))

    time_ko, time_ja = _pair(ev.get("time") or "", "time", ja=_ev_ja(ev, "timeJa"))
    time_chip = render_time_chip_html(time_ko, time_ja)
    t0_clock = event_start_clock(ev)
    t1_clock = _explicit_end_clock(ev)
    # 실제 종료 시각(JST) — 자정 넘김 공연을 자정 이후에도 유지하는 프론트 판정의 단일 기준
    end_at_iso = oshiste_event_end.effective_end_iso(ev)
    night_chip = _render_night_chip(ev)
    note_ko, note_ja = _pair(ev.get("ticketNote") or "", "ticketNote", ja=_ev_ja(ev, "ticketNoteJa"))
    # '자동 수집' 내부 문구는 메모에서 빼고, 기본 안내문은 '메모:' 라벨 없이 시간 줄 뒤에 잇는다.
    note_ko, note_ja = clean_ticket_note(note_ko), clean_ticket_note(note_ja)
    generic_note = is_generic_ticket_note(note_ko, note_ja)
    # 2026-12-31 세나님 지시(IMG_5586): 공식 링크 버튼이 바로 위에 있으면 포괄 안내문
    # '최신 정보는 공식 페이지에서 확인' 은 같은 말의 반복이라 빼서 넓은 의미만 남긴다.
    # (official-link 가 없는 카드 — detailUrl 없음·미니앱 — 은 기존처럼 유지)
    if generic_note and ev.get("detailUrl") and not mini:
        note_ko = note_ja = ""
        generic_note = False
    # 시간 칩이 상단에 이미 시간을 보여 주면 하단 메모의 '시간:' 줄은 뺀다(중복 정리).
    _show_time_in_box = bool(time_ko or time_ja) and not time_chip
    time_bit_ko = ('<strong>시간:</strong> %s' % esc(time_ko)) if _show_time_in_box else ""
    time_bit_ja = ('<strong>時間：</strong> %s' % esc(time_ja)) if _show_time_in_box else ""
    if note_ko:
        note_bit_ko = esc(note_ko) if generic_note else '<strong>메모:</strong> %s' % esc(note_ko)
    else:
        note_bit_ko = ""
    if note_ja:
        note_bit_ja = esc(note_ja) if generic_note else '<strong>メモ：</strong> %s' % esc(note_ja)
    else:
        note_bit_ja = ""
    head_ko = " · ".join([x for x in (time_bit_ko, note_bit_ko) if x])
    head_ja = " · ".join([x for x in (time_bit_ja, note_bit_ja) if x])
    is_korea = _is_korea_event(ev)
    if is_korea:
        # 🇰🇷 서울·부산 K-POP — 숙박 연계가 없으므로 '연동 숙박' 줄을 빼고 확인된 시간·메모만 보여 준다.
        box_ko = head_ko
        box_ja = head_ja
    else:
        if head_ko:
            box_ko = '%s<br>\n              <strong>연동 숙박:</strong> %s' % (head_ko, stay_ko_html)
            box_ja = '%s<br>\n              <strong>宿泊日程：</strong> %s' % (head_ja, stay_ja_html)
        else:
            box_ko = '<strong>연동 숙박:</strong> %s' % stay_ko_html
            box_ja = '<strong>宿泊日程：</strong> %s' % stay_ja_html
    detail_box_attrs = _html_attrs(box_ko, box_ja)
    if box_ko or box_ja:
        detail_box = ('<div class="access-box" %s>\n              %s\n            </div>\n            '
                      % (detail_box_attrs, box_ko))
    else:
        detail_box = ""

    alt_btn = ""
    if nights > 1 and not mini and not is_korea:
        alt_url = search_url(airbnb_search_query(ev), ci, ci + datetime.timedelta(days=1), 2)
        alt_btn = ('<a class="btn-airbnb alt" href="%s" data-ko-href="%s" data-ja-href="%s"%s>첫날 1박 (%s)</a>\n            '
                   % (esc(alt_url), esc(alt_url), esc(airbnb_ja_url(alt_url)), _airbnb_new_tab(), md(ci)))

    map_chip = venue_map_chip(ev.get("venue"), ev.get("region"), "meta-map", mini=mini,
                              city=ev.get("city") or "", venue_query=ev.get("venueQuery") or "")
    venue_map = ('\n              ' + map_chip) if map_chip else ""
    # 🏟️ 회장 가이드 칩 — 주요 20개 회장과 정확히 일치하는 카드에만 venues.html#<slug> 로 연결.
    guide_slug = "" if mini else venue_guide_slug(ev.get("venue"), _ev_ja(ev, "venueJa"), ev.get("venueJa"))
    if guide_slug:
        venue_map += ('\n              <a class="venue-guide-link meta-map" href="venues.html#%s" '
                      'data-ko="🏟️ 가이드" data-ja="🏟️ ガイド">🏟️ 가이드</a>' % esc(guide_slug))
    ta = ev.get("teamAttrs") or {}
    ta_gender = esc("|".join(ta.get("genders") or []))
    ta_category = esc("|".join(ta.get("categories") or []))
    ta_genres = esc("|".join(ta.get("genres") or []))
    ta_target = esc("|".join(ta.get("targets") or ["idol"]))
    ta_format = esc(event_format(ev))

    # --- 표시 텍스트 KO/JA 쌍 ---
    artist_ko, artist_ja = _pair(ev["artist"], "artist", ja=_ev_ja(ev, "artistJa"))
    # 표시용 제목 — 끝 `!`/`!!` 토막을 nowrap span 으로 묶어 한 글자 `!` 가 다음 줄로 떨어지지 않게(원본 데이터는 그대로)
    artist_ko_html = oshiste_landing.protect_title_html(artist_ko)
    artist_ja_html = highlight_idol_keyword_nowrap(artist_ja) if kw_kw else oshiste_landing.protect_title_html(artist_ja)
    artist_attrs = _html_attrs(artist_ko_html, artist_ja_html)

    tour_ko, tour_ja = _pair(ev.get("tour") or "", "tour", ja=_ev_ja(ev, "tourJa"))
    tour_attrs = _pair_attrs(esc(tour_ko), esc(tour_ja))
    # 자동 수집 카드의 부제목(.tour)은 내부 수집 출처 문구라 사용자 화면에 싣지 않는다.
    tour_line = "" if is_auto else ('\n          <p class="tour" %s>%s</p>' % (tour_attrs, esc(tour_ko)))

    vinfo = venue_info(ev.get("venue"))
    venue_ko, venue_ja = _pair(ev.get("venue") or "", "venue",
                               ja=(vinfo.get("name_ja") if vinfo else None) or _ev_ja(ev, "venueJa") or None)
    venue_attrs = _pair_attrs(esc(venue_ko), esc(venue_ja))

    ics_values = ics_card_attrs(ev)
    ics_btn = ('<button class="btn-ics" type="button" data-ics-save="%s" '
               'data-ko="📅 캘린더" data-ja="📅 カレンダー">📅 캘린더</button>\n            '
               % eid)
    actions = render_actions(ev, av, today, mini=mini)
    # ics(캘린더) + actions 가 정확히 3버튼이면 한 줄 고정 클래스를 붙인다(390px 모바일 줄바꿈 방지).
    stub_action_count = 1 + len([ln for ln in actions.splitlines() if ln.strip()])
    actions_cls = " row-3" if stub_action_count == 3 else ""

    return """      <article class="ticket%(auto_cls)s%(user_cls)s" data-id="%(eid)s" data-cat="%(cat)s" data-region="%(region)s" data-city="%(city)s" data-nook="%(nook_flag)s" data-auto="%(auto_flag)s" data-user="%(user_flag)s" data-search="%(search)s" data-gender="%(ta_gender)s" data-category="%(ta_category)s" data-genres="%(ta_genres)s" data-target="%(ta_target)s" data-format="%(ta_format)s" data-month="%(month)s" data-start="%(start)s" data-end="%(end)s" data-t0="%(t0)s" data-t1="%(t1)s" data-end-at="%(end_at)s" data-ics-start="%(ics_start)s" data-ics-end="%(ics_end)s" data-ics-allday="%(ics_allday)s" data-ics-title-ko="%(ics_title_ko)s" data-ics-title-ja="%(ics_title_ja)s" data-ics-loc-ko="%(ics_loc_ko)s" data-ics-loc-ja="%(ics_loc_ja)s" data-ics-desc-ko="%(ics_desc_ko)s" data-ics-desc-ja="%(ics_desc_ja)s">
        <div class="ticket-main" data-toggle="%(eid)s">
          <div class="ticket-row-top">
            <div class="tags">
              <span class="dday %(dd_class)s">%(dd_label)s</span>
              <span class="cat-pill %(cat)s">%(cat_label)s</span>
              <span class="region-pill">%(region_label)s</span>%(nook_pill)s%(overlap_pill)s%(auto_pill)s%(user_pill)s%(fan_badge)s%(kw_pill)s%(info_pill)s
            </div>
            <div class="card-tools">%(share_icon_btn)s<button class="star-btn" type="button" data-fav="%(eid)s" aria-label="관심 일정 찜하기" data-aria-ko="관심 일정 찜하기" data-aria-ja="お気に入りに追加">☆</button></div>
          </div>
          <h2 class="artist" %(artist_attrs)s>%(artist_html)s</h2>%(tour_line)s
          <div class="meta-grid">
            <div class="meta-item date-item">
              <div class="meta-lbl">날짜 · 기간</div>
              <div class="meta-val mono">%(date_label)s</div>%(time_chip)s<span class="cd-badge" hidden></span>%(night_chip)s
            </div>
            <div class="meta-item venue-item">
              <div class="meta-lbl">장소</div>
              <div class="meta-val venue-val" %(venue_attrs)s>%(venue)s</div>%(venue_map)s
            </div>
          </div>
          %(sale_line)s
        </div>
        <div class="ticket-stub">
          <div class="ticket-detail">
            %(event_info)s%(sale_box)s%(goods_box)s%(overlap_box)s%(tip_box)s%(nook_status)s%(official_link)s%(detail_box)s%(alt_btn)s
          </div>
          <div class="stub-actions%(actions_cls)s">
            %(ics_btn)s%(actions)s
          </div>
        </div>
      </article>""" % {
        "eid": eid,
        "cat": cat,
        "auto_cls": " auto" if is_auto else "",
        "user_cls": " user" if is_user else "",
        "auto_flag": "1" if is_auto else "0",
        "user_flag": "1" if is_user else "0",
        "auto_pill": auto_pill,
        "user_pill": user_pill,
        "fan_badge": fan_badge,
        "kw_pill": kw_pill,
        "info_pill": info_pill,
        "event_info": event_info,
        "official_link": official_link,
        "region": esc(ev["region"]),
        "city": esc(ev.get("city") or ""),
        "nook_flag": "1" if ev.get("nook") else "0",
        "search": esc(_search_text(ev)),
        "ta_gender": ta_gender,
        "ta_category": ta_category,
        "ta_genres": ta_genres,
        "ta_target": ta_target,
        "ta_format": ta_format,
        "month": esc(str(ev.get("start") or "")[:7]),
        "start": esc(ev.get("start") or ""),
        "end": esc(ev.get("end") or ev.get("start") or ""),
        "t0": esc(t0_clock),
        "t1": esc(t1_clock),
        "end_at": esc(end_at_iso),
        "night_chip": night_chip,
        "time_chip": time_chip,
        "ics_start": ics_values["ics_start"],
        "ics_end": ics_values["ics_end"],
        "ics_allday": ics_values["ics_allday"],
        "ics_title_ko": ics_values["ics_title_ko"],
        "ics_title_ja": ics_values["ics_title_ja"],
        "ics_loc_ko": ics_values["ics_loc_ko"],
        "ics_loc_ja": ics_values["ics_loc_ja"],
        "ics_desc_ko": ics_values["ics_desc_ko"],
        "ics_desc_ja": ics_values["ics_desc_ja"],
        "ics_btn": ics_btn,
        "dd_class": dd_class,
        "dd_label": esc(dd_label),
        "cat_label": cat_label,
        "region_label": esc(ev.get("regionLabel") or ev["region"]),
        "nook_pill": nook_pill,
        "overlap_pill": overlap_pill,
        "artist_attrs": artist_attrs,
        "artist_html": artist_ko_html,
        "tour_attrs": tour_attrs,
        "tour": esc(tour_ko),
        "tour_line": tour_line,
        "date_label": date_label_html(ev.get("dateLabel") or ev["start"]),
        "venue_attrs": venue_attrs,
        "venue": esc(venue_ko),
        "venue_map": venue_map,
        "overlap_box": overlap_box,
        "tip_box": tip_box,
        "sale_line": ticket_sale_line_html(ev, sale_now),
        "sale_box": render_ticket_sale_box(ev, sale_now),
        "goods_box": render_goods_box(ev),
        "nook_status": nook_status,
        "detail_box_attrs": detail_box_attrs,
        "detail_box_ko": box_ko,
        "detail_box": detail_box,
        "alt_btn": alt_btn,
        "actions": actions,
        "actions_cls": actions_cls,
        "share_icon_btn": share_button_html(ev["id"]),
    }


def _jsonld_script(doc) -> str:
    """JSON 문서를 <script type="application/ld+json"> 한 줄로 직렬화한다.

    </script> 조기 종료·HTML 엔티티 오해를 막기 위해 < > & 를 유니코드 이스케이프한다.
    """
    text = json.dumps(doc, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")
    return '<script type="application/ld+json">' + text + "</script>"


def _jsonld_clock(day: str, clock: str = "") -> str:
    """YYYY-MM-DD + HH:MM → JST(+09:00) ISO 8601. 시각이 없으면 날짜만."""
    day = str(day or "").strip()
    if not day:
        return ""
    m = re.match(r"^(\d{1,2}):(\d{2})$", str(clock or "").strip())
    if m and int(m.group(1)) <= 23 and int(m.group(2)) <= 59:
        return "%sT%02d:%02d:00+09:00" % (day, int(m.group(1)), int(m.group(2)))
    return day


def _jsonld_event_name(ev: dict) -> str:
    artist = str(ev.get("artistKo") or ev.get("artist") or "").strip()
    tour = str(ev.get("tourKo") or ev.get("tour") or "").strip()
    if not artist:
        return tour
    if tour and tour != artist and tour not in artist and artist not in tour:
        return artist + " — " + tour
    return artist


JSONLD_IMAGE_URL = SITE_BASE_URL + "assets/og-image.png"
# 이벤트 regionKo → 도도부현(한국어). 데이터에 도도부현 칸이 없어 확인되는 사실 범위에서만 적는다.
_JSONLD_PREF_BY_REGION_KO = {
    "오사카": "오사카부", "아메무라": "오사카부", "우메다": "오사카부", "신사이바시": "오사카부",
    "기타호리에": "오사카부", "난바": "오사카부", "덴노지·아베노": "오사카부",
    "도쿄": "도쿄도", "치바": "치바현", "후쿠오카": "후쿠오카현", "삿포로": "홋카이도",
    "나고야": "아이치현", "요코하마": "가나가와현", "고베": "효고현", "교토": "교토부",
    "사이타마": "사이타마현",
}
_VENUE_GUIDES_BY_SLUG = None


def _venue_guides_by_slug(venue_doc: dict = None) -> dict:
    """회장 가이드(실제 주소) → {slug: guide}. venue_doc 이 없으면 공개 JSON(data/venue_guides.json)에서 읽는다."""
    global _VENUE_GUIDES_BY_SLUG
    if venue_doc is not None:
        return {str(v.get("id")): v for v in (venue_doc.get("venues") or []) if isinstance(v, dict)}
    if _VENUE_GUIDES_BY_SLUG is None:
        try:
            doc = load_json(VENUE_GUIDES_PATH)
            _VENUE_GUIDES_BY_SLUG = {str(v.get("id")): v for v in (doc.get("venues") or []) if isinstance(v, dict)}
        except Exception:  # noqa: BLE001 - 가이드 JSON 이 없어도 JSON-LD 생성은 계속
            _VENUE_GUIDES_BY_SLUG = {}
    return _VENUE_GUIDES_BY_SLUG


def _postal_address_from_ko(addr_ko: str) -> dict:
    """'550-0023 오사카부 오사카시 …' 같은 회장 가이드의 실제 주소(한국어) → PostalAddress."""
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


def _jsonld_location_address(ev: dict, guides_by_slug: dict) -> dict:
    """이벤트 회장 → PostalAddress. 회장 가이드에 실제 주소가 있으면 그 주소를 쓰고,
    없으면 데이터로 확인되는 도도부현·국가만 적는다(주소를 지어내지 않는다)."""
    slug = str(ev.get("guideSlug") or "").strip() or venue_guide_slug(ev.get("venueKo"), ev.get("venueJa"))
    guide = guides_by_slug.get(slug) if slug else None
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
    """실제 공개 데이터(공연명·날짜·회장·회장 규모·페스티벌 여부)만으로 만든 짧은 한국어 설명."""
    name = _jsonld_event_name(ev)
    venue = str(ev.get("venueKo") or ev.get("venue") or "").strip()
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
    tier = str(ev.get("tierKo") or "").strip()
    if tier:
        text += " 회장 규모는 %s입니다." % tier
    if ev.get("festival"):
        text += " 공식 페스티벌 확정 일정입니다."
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
    url = _official_url(ev.get("ticketUrl")) or _official_url(ev.get("detailUrl"))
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


def build_music_event(ev: dict, venue_guides: dict = None) -> dict:
    """플래너/원장 이벤트 1건 → schema.org MusicEvent. 실제 데이터만 옮긴다(가상 필드 없음)."""
    start = str(ev.get("start") or "").strip()
    end = str(ev.get("end") or start).strip() or start
    # 종료 시각은 데이터에 직접 적힌 경우(t1Verified)에만 시각까지. 기본 2시간 가정을 지어 넣지 않는다.
    end_clock = str(ev.get("t1") or "") if ev.get("t1Verified") else ""
    node = {
        "@type": "MusicEvent",
        "name": _jsonld_event_name(ev),
        "startDate": _jsonld_clock(start, ev.get("t0") or ""),
        "endDate": _jsonld_clock(end, end_clock),
        "eventStatus": "https://schema.org/EventScheduled",
        "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
    }
    if venue_guides is None:
        venue_guides = _venue_guides_by_slug()
    venue = str(ev.get("venueKo") or ev.get("venue") or "").strip()
    if venue:
        loc = {"@type": "MusicVenue", "name": venue}
        map_url = str(ev.get("map") or "").strip()
        if map_url.startswith("https://"):
            loc["url"] = map_url
        loc["address"] = _jsonld_location_address(ev, venue_guides)
        node["location"] = loc
    artist = str(ev.get("artistKo") or ev.get("artist") or "").strip()
    if artist:
        node["performer"] = {"@type": "MusicGroup", "name": artist}
    detail = _official_url(ev.get("detailUrl"))
    if detail:
        node["url"] = detail
    node["image"] = JSONLD_IMAGE_URL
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


def build_idol_stay_jsonld(events: list, limit: int = 10, venue_doc: dict = None) -> str:
    """idol-stay.html: WebSite + WebPage + 대표 대형 공연 MusicEvent(최대 10건) ItemList."""
    items = [ev for ev in (events or []) if isinstance(ev, dict) and ev.get("start")][:limit]
    page_url = SITE_BASE_URL + "idol-stay.html"
    website = {
        "@type": "WebSite",
        "@id": page_url + "#website",
        "name": "오시스테 (Oshiste)",
        "alternateName": ["오시스테", "推しステ", "Oshiste"],
        "url": page_url,
        "inLanguage": ["ko", "ja"],
        "description": "오사카·도쿄·고베·나고야·후쿠오카의 지하아이돌·K-POP·일본 아이돌 공연 일정을 날짜별로 한눈에. 오늘 아이돌 라이브와 이번 주말 공연, 라이브 이벤트 주변 추천 숙소의 빈방까지 함께 확인하세요.",
    }
    graph = [website, {
        "@type": "WebPage",
        "@id": page_url + "#webpage",
        "url": page_url,
        "name": "오시스테 — 오사카 지하아이돌·도쿄 아이돌 공연 일정 오늘·주말 × 추천 숙소",
        "description": website["description"],
        "inLanguage": ["ko", "ja"],   # KO 기본 + JA(?lang=ja / idol-stay-ja.html) 토글 페이지 — T-375
        "isPartOf": {"@id": page_url + "#website"},
        "mainEntity": {"@id": page_url + "#events"},
    }]
    if items:
        elements = []
        guides = _venue_guides_by_slug(venue_doc) if venue_doc is not None else _venue_guides_by_slug()
        for i, ev in enumerate(items, 1):
            node = build_music_event(ev, guides)
            node["@id"] = SITE_BASE_URL + "idol-stay.html#event-" + str(ev.get("eventId") or ev.get("id") or i)
            elements.append({"@type": "ListItem", "position": i, "item": node})
        graph.append({
            "@type": "ItemList",
            "@id": SITE_BASE_URL + "idol-stay.html#events",
            "name": "오시스테 대표 대형 공연",
            "numberOfItems": len(items),
            "itemListOrder": "https://schema.org/ItemListOrderDescending",
            "itemListElement": elements,
        })
    return _jsonld_script({"@context": "https://schema.org", "@graph": graph})


def build_venues_jsonld(doc: dict) -> str:
    """venues.html: 회장 35곳 ItemList of EventVenue (공개 가이드 JSON 의 실제 이름·주소)."""
    venues = [v for v in (doc or {}).get("venues") or [] if isinstance(v, dict)]
    items = []
    for i, v in enumerate(venues, 1):
        node = {"@type": "EventVenue", "name": str(v.get("nameKo") or "").strip()}
        if v.get("nameJa"):
            node["alternateName"] = str(v["nameJa"]).strip()
        addr = str(v.get("addressKo") or "").strip()
        if addr:
            postal, street = "", addr
            m = re.match(r"^〒?(\d{3}-\d{4})\s+(.+)$", addr)
            if m:
                postal, street = m.group(1), m.group(2)
            pa = {"@type": "PostalAddress", "addressCountry": "JP", "streetAddress": street}
            if postal:
                pa["postalCode"] = postal
            node["address"] = pa
        if v.get("officialUrl"):
            node["url"] = str(v["officialUrl"]).strip()
        items.append({"@type": "ListItem", "position": i, "item": node})
    return _jsonld_script({
        "@context": "https://schema.org",
        "@type": "ItemList",
        "@id": SITE_BASE_URL + "venues.html#venues",
        "name": "오시스테 주요 회장 원정 가이드 %d곳" % len(items),
        "isPartOf": {"@id": SITE_BASE_URL + "idol-stay.html#website"},
        "numberOfItems": len(items),
        "itemListElement": items,
    })


def build_top_jsonld(top_doc: dict, venue_doc: dict = None) -> str:
    """top.html: 주목 공연 10건 ItemList of MusicEvent (실제 날짜·회장)."""
    events = [e for e in (top_doc or {}).get("events") or [] if isinstance(e, dict)]
    items = []
    guides = _venue_guides_by_slug(venue_doc) if venue_doc is not None else _venue_guides_by_slug()
    for i, ev in enumerate(events, 1):
        node = build_music_event(ev, guides)
        node["@id"] = SITE_BASE_URL + "top.html#event-" + str(ev.get("eventId") or i)
        items.append({"@type": "ListItem", "position": i, "item": node})
    return _jsonld_script({
        "@context": "https://schema.org",
        "@type": "ItemList",
        "@id": SITE_BASE_URL + "top.html#events",
        "name": "오시스테 주목 공연 TOP 10",
        "isPartOf": {"@id": SITE_BASE_URL + "idol-stay.html#website"},
        "numberOfItems": len(items),
        "itemListOrder": "https://schema.org/ItemListOrderDescending",
        "itemListElement": items,
    })


def _replace_jsonld_block(html_text: str, key: str, script_html: str) -> str:
    start = "  <!-- OSHISTE_JSONLD_START:%s -->" % key
    end = "  <!-- OSHISTE_JSONLD_END:%s -->" % key
    i = html_text.find(start)
    j = html_text.find(end)
    if i < 0 or j < 0 or j < i:
        raise SourceError("jsonld block markers missing: %s" % key)
    return html_text[:i] + start + "\n  " + script_html + "\n" + end + html_text[j + len(end):]


def _jst_clock_dt(day_str: str, clock_str: str):
    """JST 'YYYY-MM-DD' + 'HH:MM'(0~47시, 24시 이상은 다음 날) → tz-aware datetime. 실패 시 None.

    idol-stay 카드 JS jstClockMs 와 같은 규칙(라이브하우스 '25:45' 표기까지).
    """
    dm = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", str(day_str or "").strip())
    cm = re.match(r"^(\d{1,2}):(\d{2})$", str(clock_str or "").strip())
    if not dm or not cm:
        return None
    h, mi = int(cm.group(1)), int(cm.group(2))
    if h < 0 or h > 47 or mi > 59:
        return None
    try:
        base = datetime.datetime(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)), tzinfo=JST)
    except ValueError:
        return None
    return base + datetime.timedelta(hours=h, minutes=mi)


def visible_event_count(events: list, now: datetime.datetime) -> int:
    """idol-stay 목록에 지금 보이는 공연 수 — JS dropEndedTodayCards 와 같은 규칙.

    오늘(JST) 단발 공연 중 시작 시각(t0)이 있고 종료 시각(t1 또는 시작+2시간·당일 23:59 상한)이
    이미 지난 카드는 JS 가 목록·건수에서 뺀다. 그 카드를 뺀 나머지 건수를 돌려준다(ads.html 통계용).
    """
    now = now or datetime.datetime.now(JST)
    today_iso = now.date().isoformat()
    count = 0
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        start = str(ev.get("start") or "").strip()
        end = str(ev.get("end") or start).strip() or start
        t0 = event_start_clock(ev)
        t1 = _explicit_end_clock(ev)
        drop = False
        if start and start == end and start == today_iso and t0:
            start_dt = _jst_clock_dt(start, t0)
            if start_dt is not None:
                verified = _jst_clock_dt(start, t1) if t1 else None
                if verified is not None and verified > start_dt:
                    end_dt = verified
                else:
                    end_dt = start_dt + datetime.timedelta(hours=2)
                    day_end = _jst_clock_dt(start, "23:59")
                    if day_end is not None:
                        end_dt = min(end_dt, day_end + datetime.timedelta(seconds=59))
                if now > end_dt:
                    drop = True
        if not drop:
            count += 1
    return count


def update_ads_stats(events_count: int, teams_count: int, detail_count: int, today: datetime.date) -> list:
    """ads.html '지금 오시스테의 규모' 통계 카드 숫자·기준일을 공개 데이터에 맞춘다.

    · 등록 공연 일정 = idol-stay 목록에 지금 보이는 건수(오늘 종료된 단발 공연 제외 — main 의 visible_event_count).
    · 기준일 = 본문 서브문과 푸터 #updated 를 같은 날짜로 맞춘다(옛 날짜 12-22 잔존 방지).
    바뀐 [(path, text)] 만 돌려준다 — 변경이 없으면 빈 목록.
    """
    if not os.path.exists(OUT_ADS_HTML):
        return []
    with open(OUT_ADS_HTML, encoding="utf-8") as handle:
        text = handle.read()
    new = text
    for label_ko, value in (("등록 공연 일정", events_count), ("출연 팀 DB", teams_count),
                            ("상세 프로필", detail_count)):
        rx = re.compile(r'(<div class="stat-k" data-ko="%s"[^>]*>[^<]*</div>\s*<div class="stat-v">)([\d,]+)(<span)'
                        % re.escape(label_ko))
        new = rx.sub(lambda m: m.group(1) + format(value, ",") + m.group(3), new, count=1)
    ko_date = "%d년 %d월 %d일" % (today.year, today.month, today.day)
    ja_date = "%d年%d月%d日" % (today.year, today.month, today.day)
    new = re.sub(r'data-ko="\d{4}년 \d{1,2}월 \d{1,2}일 기준 공개 데이터입니다\."',
                 'data-ko="%s 기준 공개 데이터입니다."' % ko_date, new, count=1)
    new = re.sub(r'data-ja="\d{4}年\d{1,2}月\d{1,2}日時点の公開データです。"',
                 'data-ja="%s時点の公開データです。"' % ja_date, new, count=1)
    new = re.sub(r'>\d{4}년 \d{1,2}월 \d{1,2}일 기준 공개 데이터입니다\.<',
                 '>%s 기준 공개 데이터입니다.<' % ko_date, new, count=1)
    # 푸터 기준일(#updated) — 본문 기준일과 같은 날짜(ISO)로 맞춘다.
    iso_date = today.isoformat()
    new = re.sub(
        r'(<div class="updated" id="updated" data-ko=")기준일: [^"]*(" data-ja=")基準日: [^"]*(">)[^<]*(</div>)',
        lambda m: (m.group(1) + "기준일: " + iso_date + m.group(2) + "基準日: " + iso_date
                   + m.group(3) + "기준일: " + iso_date + m.group(4)), new, count=1)
    if new == text:
        return []
    return [(OUT_ADS_HTML, new)]


def update_static_jsonld(top_doc: dict, venue_doc: dict = None) -> list:
    """top.html·venues.html 의 JSON-LD 블록을 최신 공개 데이터로 다시 채운다.

    바뀐 [(path, text)] 만 돌려준다 — 변경이 없으면 빈 목록.
    """
    updates = []
    if top_doc and os.path.exists(OUT_TOP_HTML):
        with open(OUT_TOP_HTML, encoding="utf-8") as handle:
            text = handle.read()
        new_text = _replace_jsonld_block(text, "top", build_top_jsonld(top_doc, venue_doc))
        if new_text != text:
            updates.append((OUT_TOP_HTML, new_text))
    if venue_doc and os.path.exists(OUT_VENUES_HTML):
        with open(OUT_VENUES_HTML, encoding="utf-8") as handle:
            text = handle.read()
        new_text = _replace_jsonld_block(text, "venues", build_venues_jsonld(venue_doc))
        if new_text != text:
            updates.append((OUT_VENUES_HTML, new_text))
    return updates


# --------------------------------------------------------------------------- ① 카드 지연 로딩(경량화)
# 2026-12-27 유키 점검 ① — idol-stay.html 33MB → 첫 화면 카드만 인라인 HTML,
# 나머지 카드는 data/idol_stay_events_chunk_XX.json 으로 나눠 화면에 보일 때만 불러온다.
# 필터·검색·월 탭·팀 달력은 인라인 JSON 색인(rows)만으로 먼저 계산하고, 보이는 카드만 청크에서 채운다.
INLINE_CARD_LIMIT = 40      # 첫 화면 HTML 에 인라인으로 싣는 카드 수(기본 월 상위 40장 = 첫 페이지와 같다)
CARD_CHUNK_SIZE = 100       # 청크 JSON 1장에 담는 카드 수
CARD_CHUNK_PREFIX = "data/idol_stay_events_chunk_"
_NORM_TEAM_RE = re.compile(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+")


def norm_team_key(text) -> str:
    """템플릿 normTeam() 과 같은 규칙 — NFKC 소문자 후 한글·가나·한자·영숫자만 남긴다."""
    s = unicodedata.normalize("NFKC", str(text or "")).lower()
    return _NORM_TEAM_RE.sub("", s)


def _card_lineup(ev: dict) -> list:
    """render_event_info 가 출연 칩을 만드는 순서와 같은 목록(빈 값 제거·trim)."""
    return [str(a).strip() for a in (ev.get("lineup") or []) if str(a).strip()]


def event_team_keys(ev: dict) -> list:
    """카드 출연 칩(.act-chip.team-link[data-team])의 정규화 키 목록 — 내 오시 필터용."""
    out, seen = [], set()
    for a in _card_lineup(ev):
        key = norm_team_key(_team_clean(a) or a)
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out


def card_team_names(events: list) -> dict:
    """정규화 팀 키 → [KO명, JA명] (DOM 의 OSHI_NAMES 와 같은 순서, 먼저 보인 칩이 이긴다)."""
    names = {}
    for ev in events:
        lineup = _card_lineup(ev)
        for i, a in enumerate(lineup):
            key = norm_team_key(_team_clean(a) or a)
            if not key or key in names:
                continue
            nm_ko, nm_ja = _lineup_pair(ev, i, a)
            names[key] = [nm_ko, nm_ja]
    return names


def card_meta_row(ev: dict) -> list:
    """카드 1장의 필터용 메타(인라인 JSON 1행) — JS 가 DOM 없이 거르고 셀 수 있는 최소 필드.

    [0]id [1]cat [2]region [3]target [4]format [5]auto [6]user [7]start [8]end
    [9]t0 [10]t1 [11]search [12]teams(정규화 키 목록) [13]endAt(실제 종료 시각 ISO, JST)
    """
    ta = ev.get("teamAttrs") or {}
    return [
        str(ev.get("id") or ""),
        str(ev.get("cat") or ""),
        str(ev.get("region") or ""),
        "|".join(ta.get("targets") or ["idol"]),
        event_format(ev),
        "1" if ev.get("auto") else "0",
        "1" if ev.get("user") else "0",
        str(ev.get("start") or ""),
        str(ev.get("end") or ev.get("start") or ""),
        event_start_clock(ev),
        _explicit_end_clock(ev),
        _search_text(ev),
        event_team_keys(ev),
        oshiste_event_end.effective_end_iso(ev),
    ]


def render_page_payload(template: str, events: list, availability: list, today: datetime.date,
                        updated: str, jsonld_events: list = None, now: datetime.datetime = None):
    """(idol-stay.html 문자열, {청크 파일명: JSON 문자열}) — 첫 INLINE_CARD_LIMIT 장만 HTML 인라인."""
    av_by_id = {a["id"]: a for a in availability}
    card_html = [render_card(ev, av_by_id[ev["id"]], today, now=now) for ev in events]
    inline_count = min(len(card_html), INLINE_CARD_LIMIT)
    chunks = []
    for idx in range(inline_count):
        chunks.append(card_html[idx])
        strip_kind = AFF_STRIP_AFTER.get(idx + 1)
        if strip_kind and (idx + 1) < len(events):
            chunks.append(render_aff_strip(strip_kind))
    cards = "\n".join(chunks)

    # 나머지 카드 → data/idol_stay_events_chunk_XX.json (100장씩)
    chunk_docs = {}
    rest = card_html[inline_count:]
    for ci in range(0, len(rest), CARD_CHUNK_SIZE):
        part = rest[ci:ci + CARD_CHUNK_SIZE]
        name = "%s%02d.json" % (CARD_CHUNK_PREFIX, ci // CARD_CHUNK_SIZE)
        doc = {
            "schema": 1,
            "chunk": ci // CARD_CHUNK_SIZE,
            "from": inline_count + ci,
            "to": inline_count + ci + len(part),
            "count": len(part),
            "html": part,
        }
        chunk_docs[name] = json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n"

    index_doc = {
        "inline": inline_count,
        "chunkSize": CARD_CHUNK_SIZE,
        "chunkPrefix": CARD_CHUNK_PREFIX,
        # 카드 청크 캐시 버스터 — 재생성마다 바뀌는 버전(?v=)으로 브라우저의 옛 청크 캐시를 비운다.
        "ver": (now.strftime("%Y%m%d%H%M") if isinstance(now, datetime.datetime) else today.strftime("%Y%m%d")),
        "total": len(events),
        "teams": card_team_names(events),
        "rows": [card_meta_row(ev) for ev in events],
    }
    # <script type="application/json"> 안에 넣으므로 </ 가 있으면 닫힘 태그 오해를 막게 이스케이프한다.
    index_json = json.dumps(index_doc, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    starts = [datetime.date.fromisoformat(e["start"]) for e in events]
    ends = [datetime.date.fromisoformat(e["end"]) for e in events]
    span = "%s–%s" % (min(starts).strftime("%Y.%m"), max(ends).strftime("%Y.%m"))
    osaka = sum(1 for e in events if e["region"] == "osaka")
    kobe = sum(1 for e in events if e["region"] == "kobe")
    chika = sum(1 for e in events if e["cat"] in ("chika", "oshi"))
    auto_count = sum(1 for e in events if e.get("auto"))
    user_count = sum(1 for e in events if e.get("user"))

    tokens = {
        "<!--IDOL_CARDS-->": cards,
        "__IDOL_INDEX_JSON__": index_json,
        "__IDOL_SPAN__": span,
        "__IDOL_TOTAL__": str(len(events)),
        "__IDOL_AUTO__": str(auto_count),
        "__IDOL_USER__": str(user_count),
        "__IDOL_OSAKA__": str(osaka),
        "__IDOL_OSAKA_LABEL__": "오사카 (고베 %d)" % kobe,
        "__IDOL_OSAKA_LABEL_JA__": "大阪（神戸 %d）" % kobe,
        "__IDOL_CHIKA__": str(chika),
        "__IDOL_DATE__": today.isoformat(),
        "__IDOL_MONTH__": today.strftime("%Y-%m"),
        "<!--IDOL_JSONLD-->": build_idol_stay_jsonld(
            jsonld_events if jsonld_events is not None else events, limit=10),
    }
    out = template
    for token, value in tokens.items():
        if token not in out:
            raise SourceError("template placeholder missing: %s" % token)
        out = out.replace(token, value)
    # 푸터 자동 갱신 문구가 빠지면서 갱신 시각 토큰은 선택값이 됐다(남아 있으면 채워 준다).
    out = out.replace("__IDOL_UPDATED__", updated)
    return out, chunk_docs


def render_page(template: str, events: list, availability: list, today: datetime.date, updated: str,
                jsonld_events: list = None, now: datetime.datetime = None) -> str:
    """호환용 — HTML 만 돌려준다(청크는 render_page_payload)."""
    return render_page_payload(template, events, availability, today, updated, jsonld_events, now)[0]


def remove_stale_card_chunks(chunk_docs: dict) -> int:
    """이번에 만들지 않은 청크 JSON(이벤트가 줄어 청크 수가 줄어든 경우)을 지운다."""
    import glob
    keep = {os.path.basename(name) for name in chunk_docs}
    removed = 0
    for path in glob.glob(os.path.join(BASE, CARD_CHUNK_PREFIX + "*.json")):
        if os.path.basename(path) in keep:
            continue
        try:
            os.remove(path)
            removed += 1
        except OSError:
            pass
    return removed


# --------------------------------------------------------------------------- 내 원정 플래너 색인

_PLANNER_CAT_KO = {"kpop": "K-POP", "jidol": "일본 아이돌", "chika": "지하아이돌", "artist": "아티스트", "oshi": "오시카츠"}
_PLANNER_CAT_JA = {"kpop": "K-POP", "jidol": "日本アイドル", "chika": "地下アイドル", "artist": "アーティスト", "oshi": "推し活"}
# 지역 라벨(한국어) → 일본어 표시. idol-stay 언어 전환표와 같은 값이며, 새 라벨이 생겨도
# 일본어 칸에는 한글이 절대 남지 않도록 아래 fallback 에서 걸러 낸다.
_PLANNER_REGION_JA = {
    "오사카": "大阪", "고베": "神戸", "도쿄·요코하마": "東京・横浜", "전국": "全国",
    "서울": "ソウル", "부산": "釜山", "우메다": "梅田", "아메무라": "アメ村",
    "기타호리에": "北堀江", "신사이바시": "心斎橋", "난바": "難波", "도쿄": "東京",
    "덴노지·아베노": "天王寺・阿倍野",
    "요코하마": "横浜", "나고야": "名古屋", "후쿠오카": "福岡", "도쿄권": "東京圏",
    "오사카·도쿄": "大阪・東京", "우메다·신주쿠": "梅田・新宿", "교토": "京都",
    "사이타마": "埼玉", "치바": "千葉", "삿포로": "札幌", "가와사키": "川崎",
    "아이치": "愛知", "센다이": "仙台", "시즈오카": "静岡", "다카마쓰": "高松",
    "오키나와": "沖縄", "오이타": "大分", "미야기": "宮城", "가나자와": "金沢",
    "효고": "兵庫", "나라": "奈良", "시가": "滋賀", "오카야마": "岡山", "히로시마": "広島",
    "홋카이도": "北海道", "구마모토": "熊本", "가고시마": "鹿児島", "니가타": "新潟",
    "도치기": "栃木", "군마": "群馬", "이바라키": "茨城", "야마나시": "山梨",
    "나가노": "長野", "기후": "岐阜", "미에": "三重", "시마네": "島根", "도쿠시마": "徳島",
    "고치": "高知", "사가": "佐賀", "나가사키": "長崎", "미야자키": "宮崎",
    "이시카와": "石川", "도야마": "富山", "후쿠이": "福井", "야마구치": "山口",
    "돗토리": "鳥取", "와카야마": "和歌山", "에히메": "愛媛", "가가와": "香川",
    "서울·부산": "ソウル・釜山", "한국": "韓国",
    "경기": "京畿", "인천": "仁川", "대구": "大邱", "대전": "大田", "광주": "光州",
    "울산": "蔚山", "제주": "済州", "강원": "江原", "충북": "忠清北道", "충남": "忠清南道",
    "전북": "全羅北道", "전남": "全羅南道", "경북": "慶尚北道", "경남": "慶尚南道",
}
_PLANNER_REGION_HINT_JA = {"osaka": "大阪", "kobe": "神戸", "tokyo": "東京",
                           "other": "日本", "korea": "韓国", "seoul": "ソウル", "busan": "釜山"}


def planner_cat_pair(ev: dict):
    """플래너 카테고리 배지 (KO, JA). 아티스트·애니/2.5D 는 target 으로 구분한다."""
    ta = ev.get("teamAttrs") or {}
    targets = set(ta.get("targets") or [])
    tt = str(ev.get("targetType") or "").strip().lower()
    if tt and not targets:
        targets.add(tt)
    if "artist" in targets:
        return "아티스트", "アーティスト"
    if "character" in targets:
        return "애니·2.5D", "アニメ・2.5D"
    cat = str(ev.get("cat") or "oshi")
    return _PLANNER_CAT_KO.get(cat, "오시카츠"), _PLANNER_CAT_JA.get(cat, "推し活")


def planner_region_pair(ev: dict):
    """지역 배지 (KO, JA). JA 쪽에 한글이 남지 않게 항상 일본어로 떨어뜨린다."""
    ko = str(ev.get("regionLabel") or "").strip() or str(ev.get("region") or "")
    ja = _PLANNER_REGION_JA.get(ko, "")
    if not ja:
        cand = _gen_ja(ko)
        ja = cand if cand and not has_ko(cand) and has_ja(cand) else _PLANNER_REGION_HINT_JA.get(str(ev.get("region") or ""), "日本")
    return ko, ja


def _http_url(value) -> str:
    u = str(value or "").strip()
    return u if u.startswith(("https://", "http://")) else ""


# 제3자 일정 집계 사이트(포털) — 공식 링크가 아니므로 JSON-LD 의 url·offers.url·organizer.url 에
# 쓰지 않는다. 공식 링크가 없으면 그 필드를 비운다(2026-12-25 ラジオクレイジー 오정보 수정).
AGGREGATOR_HOSTS = ("idol-live.net", "idolgenba.com", "idolwatch.jp", "eventernote.com", "livefans.jp")


def is_aggregator_url(url) -> bool:
    """제3자 일정 집계 사이트 주소인가."""
    u = _http_url(url)
    if not u:
        return False
    host = re.sub(r"^https?://", "", u).split("/", 1)[0].split(":", 1)[0].lower()
    return any(host == h or host.endswith("." + h) for h in AGGREGATOR_HOSTS)


def _official_url(value) -> str:
    """HTTP(S) URL 중 제3자 집계 사이트가 아닌 공식 링크만. 아니면 빈 문자열."""
    u = _http_url(value)
    return "" if (not u or is_aggregator_url(u)) else u


# organizer.url 로 쓸 공식 링크 우선순위: 공식 사이트 → X → 링크허브 → SNS.
_ORGANIZER_LINK_KEYS = ("site", "official", "x", "link", "instagram", "youtube", "tiktok", "shop")


def _official_link_url(links) -> str:
    """공식 사이트·X·링크허브·SNS 중 우선순위가 가장 높은 HTTP(S) URL. 없으면 빈 문자열."""
    if not isinstance(links, dict):
        return ""
    for key in _ORGANIZER_LINK_KEYS:
        url = _official_url(links.get(key))
        if url:
            return url
    return ""


def _team_link_lookup(profiles: dict) -> dict:
    """_norm_name(팀명·별칭) → 팀 공식 URL (idol_team_profiles.json links 에 있는 값만)."""
    lookup = {}
    for pkey, prow in (profiles or {}).items():
        if not isinstance(prow, dict):
            continue
        url = _official_link_url(prow.get("links"))
        if not url:
            continue
        lookup[pkey] = url
        for alias in prow.get("aliases") or []:
            akey = _norm_name(str(alias))
            if akey and akey not in lookup:
                lookup[akey] = url
    return lookup


def event_ticket_url(ev: dict) -> str:
    """실제 예매 링크(ticketLinks·ticketUrl) 중 첫 HTTP(S) 공식 URL. 없으면 빈 문자열.
    제3자 집계 사이트 주소는 예매 링크로 쓰지 않는다."""
    for t in ev.get("ticketLinks") or []:
        url = _official_url(t.get("url") if isinstance(t, dict) else t)
        if url:
            return url
    return _official_url(ev.get("ticketUrl"))


def event_organizer_url(ev: dict, team_links: dict = None) -> str:
    """확인된 공식/이벤트 URL — 순서대로 첫 값.

    1) 출연진 공식 링크(artistLinks site → x → youtube …)
    2) 팀 프로필 공식 URL(idol_team_profiles.json links) — 공연 아티스트명이 팀과 같을 때
    3) 공식 일정 출처(sourceUrl) → 실제 이벤트 상세(detailUrl) → 예매 링크(ticketUrl)
    제3자 집계 사이트(idol-live.net·idolgenba.com·idolwatch.jp)는 건너뛴다.
    어느 것도 없으면 빈 문자열 — 사이트 자체 주소를 organizer.url 로 지어 넣지 않는다.
    """
    for a in ev.get("artistLinks") or []:
        if isinstance(a, dict):
            url = _official_link_url({k: a.get(k) for k in ("site", "x", "youtube", "instagram", "tiktok")})
            if url:
                return url
    # 확인된 주최자 공식 URL(예: LivePocket JSON-LD organizer.url) — 집계 사이트는 거른다.
    own = _official_url(ev.get("organizerUrl"))
    if own:
        return own
    if team_links:
        for key in ("artistKo", "artistJa", "artist"):
            name = _team_clean(str(ev.get(key) or ""))
            if not name:
                continue
            url = team_links.get(_norm_name(name))
            if url and not is_aggregator_url(url):
                return url
    source = _official_url(ev.get("sourceUrl"))
    if source:
        return source
    detail = _official_url(ev.get("detailUrl"))
    if detail:
        return detail
    return event_ticket_url(ev)


_SOLD_OUT_RE = re.compile(r"(매진|솔드아웃|完売|満員|売り切れ|sold\s*out)", re.I)


def event_sold_out(ev: dict) -> bool:
    """데이터에 매진 표기가 명시된 이벤트만 True (예: 공연명 'SOLD OUT', 안내문 '전 일정 매진').
    '매진 주의' 같은 주의 문구는 매진 표기로 보지 않는다."""
    for key in ("artist", "artistKo", "artistJa", "noteKo", "noteJa", "priceKo", "priceJa",
                "price", "price_ja", "ticketNote", "ticketNoteJa"):
        text = str(ev.get(key) or "").replace("매진 주의", "")
        if text and _SOLD_OUT_RE.search(text):
            return True
    return False


_PRICE_DRINK_CTX = re.compile(
    r"(?:1D(?!AY)|1Ｄ(?!ＡＹ)|1Drink|1ドリンク|ドリンク|Drink|drink|DRINK|ﾜﾝﾄﾞﾘ|ワンドリ|D代|Ｄ代|手数料|수수료|別途|별도|配信|ツイキャス|オンライン|"
    r"手売り?|手売券)")


def parse_min_jpy_price(text):
    """가격 문구에서 실제 최저 티켓 가격(엔)을 읽는다. 드링크·수수료·할증액은 제외. 없으면 None.

    천 단위 마침표 표기('¥2.000' — CreAto 공식 등)와 전각 숫자는 yen_number_to_int 로 읽는다
    (2026-12-30 水野樺恋生誕祭 priceJpy=2 원인: '¥2.000' 을 '2' 로 잘라 읽어 최저가로 잡힘).
    """
    t = extra_sources.normalize_yen_text(re.sub(r"https?://\S+", " ", str(text or "")))
    cands = []
    for m in re.finditer(r"[¥￥]\s*([0-9][0-9,.]*)|([0-9][0-9,.]*)\s*円", t):
        num = extra_sources.yen_number_to_int(m.group(1) or m.group(2))
        if num is None:
            continue
        before = t[max(0, m.start() - 12):m.start()]
        if _PRICE_DRINK_CTX.search(before) or before.rstrip().endswith(("+", "＋")):
            continue
        cands.append(num)
    if cands:
        return min(cands)
    if re.search(r"(無料|FREE|フリー|무료)", t, re.I):
        return 0
    return None


def event_price_jpy(ev: dict):
    """실제 가격 문구(price·priceKo·priceJa·price_ja)에서 읽은 최저 엔화 가격. 못 읽으면 None.
    가격 칸이 비어 있을 때만 ticketNote 의 티켓 가격 문구(전석·지정석·일반 등)를 보되,
    굿즈·드링크(별도) 문구는 티켓 가격이 아니므로 읽지 않는다."""
    for key in ("price", "priceKo", "priceJa", "price_ja"):
        text = str(ev.get(key) or "").strip()
        if not text:
            continue
        price = parse_min_jpy_price(text)
        if price is not None:
            return price
    note = str(ev.get("ticketNote") or "").strip()
    if note and _PRICE_TICKETNOTE_CTX.search(note) and not _PRICE_GOODS_CTX.search(note):
        return parse_min_jpy_price(note)
    return None


_PRICE_TICKETNOTE_CTX = re.compile(r"(전석|지정석|자유석|일반|전방|입장|티켓|前売|当日|券|ADV|DOOR)", re.I)
_PRICE_GOODS_CTX = re.compile(r"(굿즈|グッズ|物販|스티커|뽑기|드링크|ドリンク|별도|別途)", re.I)


def _finalize_ticket_sales(sales, now):
    """ticketSales 에 지금 시각(JST) 기준 status(open/upcoming/closed)를 채운다."""
    try:
        import idol_extra_sources as _extra
        return _extra.finalize_ticket_sales(sales, now)
    except Exception:  # noqa: BLE001
        return [dict(s) for s in (sales or []) if isinstance(s, dict)]


_LIST_SORT_MISSING_CLOCK = "99:99"


def event_start_clock(ev: dict) -> str:
    """카드 시작 시각 'HH:MM' — startTime → openTime → time/timeText 의 START·開演 → 첫 HH:MM.

    시각 단서가 없으면 빈 문자열(추정하지 않는다). 플래너 색인의 t0·카드 data-t0 와 같은 값이다.
    """
    if not isinstance(ev, dict):
        return ""
    t0 = str(ev.get("t0") or "").strip()
    m = _ICS_HHMM_EXACT.match(t0)
    if m:
        clock = _ics_clock(m.group(1), m.group(2))
        if clock:
            return clock
    st, _en, allday = ics_clock_range(ev)
    if st and not allday:
        return st
    return ""


def event_list_sort_key(ev: dict):
    """목록 카드 정렬 키 — 지하 아이돌(cat == "chika") 먼저 → start 오름차순 → 시작 시각 빠른 순 → id 순.

    2026-12-27 세나님 지시 "카드 순서도 날짜 그리고 빠른 시간 순서 대로 카드 순서 바꿔줘":
    같은 날이면 시작 시각(t0)이 빠른 카드가 먼저 온다. 시작 시각이 없는 카드는 그날 맨 뒤("99:99").
    """
    ev = ev if isinstance(ev, dict) else {}
    clock = event_start_clock(ev) or _LIST_SORT_MISSING_CLOCK
    return (0 if str(ev.get("cat") or "") == "chika" else 1,
            str(ev.get("start") or ""), clock, str(ev.get("id") or ""))


def sort_events_for_list(events: list) -> list:
    """idol-stay 목록 카드·플래너 색인·빈방 JSON 공통 순서.

    2026-12-27 세나님 지시 "지하, 지하 아이돌 걸 먼저 제일 위로 올리자" +
    "카드 순서도 날짜 그리고 빠른 시간 순서 대로 카드 순서 바꿔줘":
    cat == "chika" 가 상위 → 그 안에서 start 오름차순 → 시작 시각(t0) 빠른 순 → id 순.
    나머지 카테고리도 같은 기준. 필터·건수 집계는 카드 순서와 무관하게 그대로 동작한다.
    """
    return sorted([e for e in (events or []) if isinstance(e, dict)], key=event_list_sort_key)


# T-362 #15/#16 — 포털·라이브하우스 캐시에 예전 로직으로 저장된 KO 라벨·당일권 안내문을
# 캐시가 새로 수집되기를 기다리지 않고 JA 원문에서 매 동기화마다 다시 만든다.
_WALKIN_NOTE_KO_FIXED = {
    "ADV/DOOR": "예매·당일권 있음",
    "前売→当日": "당일권 있음",
    "当日料金": "당일권 있음",
    "当日券あり": "당일권 있음",
    # 무료 관람(観覧無料) 표기 — 무료 야외·인스토어 소스의 당일권 근거 문구.
    "観覧無料": "관람 무료",
    "入場無料": "입장 무료",
    "当日券なし": "당일권 없음",
    "前売のみ": "사전 판매만",
    "事前予約のみ": "사전 예약만",
    "完全予約制": "완전 예약제",
    "全席予約制": "전석 예약제",
    "SOLD OUT": "매진",
    "完売": "매진",
}


def walkin_note_ko_from_ja(note_ja: str) -> str:
    """walkInNoteJa(공식 근거 문구) → KO 안내문. 모르는 형태면 빈 문자열."""
    ja = str(note_ja or "").strip()
    if not ja:
        return ""
    if ja in _WALKIN_NOTE_KO_FIXED:
        return _WALKIN_NOTE_KO_FIXED[ja]
    m = re.match(r"^当日券\s*\+\s*¥([\d,]+)$", ja)
    if m:
        return "당일권 +¥%s" % m.group(1)
    m = re.match(r"^当日券\s*¥([\d,]+)$", ja)
    if m:
        return "당일권 ¥%s" % m.group(1)
    return ""


def refresh_event_ko_fields(events: list) -> int:
    """ticketSales.labelKo · walkInNoteKo 를 JA 원문 기준으로 다시 계산한다."""
    changed = 0
    for ev in events or []:
        if not isinstance(ev, dict):
            continue
        sales = ev.get("ticketSales")
        if isinstance(sales, list):
            for s in sales:
                if not isinstance(s, dict):
                    continue
                lja = str(s.get("labelJa") or "").strip()
                if not lja:
                    continue
                new = extra_sources.ticket_sales_label_ko(lja, str(s.get("kind") or ""))
                if new and new != s.get("labelKo"):
                    s["labelKo"] = new
                    changed += 1
        nja = str(ev.get("walkInNoteJa") or "").strip()
        if nja:
            nko = walkin_note_ko_from_ja(nja)
            if nko and nko != ev.get("walkInNoteKo"):
                ev["walkInNoteKo"] = nko
                changed += 1
    return changed


def build_planner_doc(events: list, now: datetime.datetime, profiles: dict = None) -> dict:
    """planner.html 용 경량 이벤트 색인(공개 정보만).

    찜 목록은 브라우저 localStorage(fav:<id>)에만 있고 서버에는 없다. 플래너는 이 색인에서
    찜한 id 의 표시 정보·시간·캘린더 저장 값을 찾는다. KO/JA 문자열은 모두 _pair 레이어를
    거쳐 각 언어에 다른 언어 문자가 섞이지 않는다.
    """
    if profiles is None:
        profiles = load_team_profiles()
    team_links = _team_link_lookup(profiles)
    out = []
    for ev in events:
        vinfo = venue_info(ev.get("venue"))
        artist = _pair(ev.get("artist") or "", "artist", ja=_ev_ja(ev, "artistJa"))
        tour = _pair(ev.get("tour") or "", "tour", ja=_ev_ja(ev, "tourJa"))
        venue = _pair(ev.get("venue") or "", "venue",
                      ja=(vinfo.get("name_ja") if vinfo else None) or _ev_ja(ev, "venueJa"))
        time_pair = _pair(ev.get("time") or "", "time", ja=_ev_ja(ev, "timeJa"))
        cat_ko, cat_ja = planner_cat_pair(ev)
        region_ko, region_ja = planner_region_pair(ev)
        st, _en, allday = ics_clock_range(ev)
        timed = bool(st) and not allday
        end_clock = _explicit_end_clock(ev) if timed else ""
        sched = ics_schedule(ev)
        rec = {
            "id": str(ev.get("id") or ""),
            "cat": str(ev.get("cat") or ""),
            "catKo": cat_ko, "catJa": cat_ja,
            "region": str(ev.get("region") or ""),
            "regionKo": region_ko, "regionJa": region_ja,
            "start": str(ev.get("start") or ""),
            "end": str(ev.get("end") or ev.get("start") or ""),
            "artistKo": artist[0], "artistJa": artist[1],
            "tourKo": tour[0], "tourJa": tour[1],
            "venueKo": venue[0], "venueJa": venue[1],
            "timeKo": time_pair[0], "timeJa": time_pair[1],
            "t0": st if timed else "",
            "t1": (end_clock or _ics_add_clock(st, _ICS_DEFAULT_MINUTES)) if timed else "",
            # 실제 종료 시각(자정 넘김 포함, JST) — 카드 data-end-at·top.html D-day 와 같은 규칙
            "endAt": oshiste_event_end.effective_end_iso(ev),
            "allday": not timed,
            "nook": bool(ev.get("nook")),
            "map": venue_map_url(ev.get("venue") or "", ev.get("region") or "",
                                 ev.get("city") or "", ev.get("venueQuery") or ""),
            "cal": {"allday": bool(sched["allday"]), "start": sched["dtstart"], "end": sched["dtend"]},
        }
        if end_clock:
            # 종료 시각이 데이터에 직접 적힌 경우만 — 기본 2시간 가정(t1)을 JSON-LD 에 쓰지 않게 한다.
            rec["t1Verified"] = True
        if ev.get("detailUrl"):
            rec["detailUrl"] = str(ev["detailUrl"])
        ticket_url = event_ticket_url(ev)
        if ticket_url:
            rec["ticketUrl"] = ticket_url
        price_jpy = event_price_jpy(ev)
        if price_jpy is not None:
            rec["priceJpy"] = price_jpy
        organizer_url = event_organizer_url(ev, team_links)
        if organizer_url:
            rec["organizerUrl"] = organizer_url
        org_name = str(ev.get("organizerName") or "").strip()
        if org_name:
            # KO 표시 레이어: 일본어 주최자명(예: LivePocket JSON-LD 의 販売원)은 한국어 발음으로.
            # landing JSON-LD 의 KO 문자열에 일본어가 남지 않게 한다(원문 데이터는 그대로).
            rec["organizerName"] = ja_to_ko(org_name) if has_ja(org_name) else org_name
        if event_sold_out(ev):
            rec["soldOut"] = True
        elif ev.get("ticketInStock") is True:
            rec["ticketInStock"] = True
        # Offer.validFrom: 실제 티켓 판매 개시일(ticketSaleStart)이 데이터에 있을 때만.
        # 동기화 기준일을 판매 개시일로 지어 넣지 않는다.
        sale_start = str(ev.get("ticketSaleStart") or "").strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}", sale_start):
            rec["validFrom"] = sale_start[:10]
        # 🎫 티켓 판매 일정(회차별)과 당일권(워크인) 가능 여부 — 공식 페이지에서 확인된 값만.
        # 없으면 walkIn="unknown" (가능/불가 단정 금지).
        sales = _finalize_ticket_sales(ev.get("ticketSales"), now)
        if sales:
            rec["ticketSales"] = sales
            sale_starts = [s["start"] for s in sales if s.get("start")]
            sale_ends = [s["end"] for s in sales if s.get("end")]
            if sale_starts:
                rec["saleStart"] = min(sale_starts)
            if sale_ends:
                rec["saleEnd"] = max(sale_ends)
        if not rec.get("saleStart") and rec.get("validFrom"):
            rec["saleStart"] = rec["validFrom"]
        if not rec.get("saleEnd"):
            ev_end = str(ev.get("saleEnd") or "").strip()
            if ev_end:
                rec["saleEnd"] = ev_end
        walk_in = str(ev.get("walkIn") or "unknown").strip().lower()
        rec["walkIn"] = walk_in if walk_in in ("ok", "ng") else "unknown"
        if ev.get("walkInNoteJa"):
            rec["walkInNoteJa"] = str(ev["walkInNoteJa"])
        if ev.get("walkInNoteKo"):
            rec["walkInNoteKo"] = str(ev["walkInNoteKo"])
        out.append(rec)
    return {"schema": 1, "generatedAt": now.isoformat(timespec="seconds"),
            "count": len(out), "events": out}


# --------------------------------------------------------------------------- 회장 가이드 칩 · 주목 공연 TOP 10
# 2번: 주요 회장 원정 가이드 35곳 — venues.html 이 읽는 data/venue_guides.json 과 같은 슬러그.
#       공연 카드 회장 이름이 이 목록과 '정확히' 같을 때만 🏟️ 가이드 칩을 붙인다(복수 회장 표기는 제외).
GUIDE_SLUG_VENUES = {
    "kyocera-dome-osaka": ("교세라돔 오사카", "교세라돔 오사카(오사카돔)", "京セラドーム大阪", "京セラドーム大阪(大阪ドーム)"),
    "osaka-jo-hall": ("오사카조 홀", "오사카조홀", "大阪城ホール"),
    "zepp-namba": ("Zepp 난바 (OSAKA)", "Zepp Namba (OSAKA)"),
    "americamura-drop": ("아메리카무라 DROP", "アメリカ村 DROP"),
    "americamura-beyond": ("아메리카무라 BEYOND", "アメリカ村 BEYOND"),
    "fanj-twice": ("아메리카무라 FANJ twice", "アメリカ村 FANJ twice", "americamura FANJ twice"),
    "osaka-muse": ("OSAKA MUSE",),
    "kobe-world-memorial-hall": ("고베 월드기념홀", "神戸ワールド記念ホール"),
    "tokyo-dome": ("도쿄돔", "도쿄돔 (Tokyo Dome)", "東京ドーム"),
    "k-arena-yokohama": ("K아레나 요코하마", "Kアリーナ横浜"),
    "yokohama-arena": ("요코하마 아레나", "横浜アリーナ"),
    "ariake-arena": ("아리아케 아레나", "有明アリーナ"),
    # ↓ 2026-12-22 추가 8곳 (venue_guides_extra.json)
    "bigcat": ("BIGCAT (빅캣)", "BIGCAT", "빅캣", "신사이바시 BIGCAT", "心斎橋 BIGCAT", "오사카 BIGCAT"),
    "namba-hatch": ("난바 Hatch", "난바Hatch", "난바 해치", "なんばHatch", "NAMBA Hatch"),
    "gorilla-hall-osaka": ("고릴라 홀 오사카 (GORILLA HALL OSAKA)", "고릴라 홀 오사카", "고릴라 홀",
                           "GORILLA HALL OSAKA", "GORILLA HALL"),
    # ↓ 2026-12-27 추가 오사카 3곳 (venue_guides.json 20→23곳)
    "umeda-amhall": ("梅田amHALL", "우메다amHALL", "梅田amHALL(アムホール)", "amHALL"),
    "shinsaibashi-varon": ("心斎橋 VARON", "心斎橋VARON", "신사이바시 VARON", "신사이바시VARON"),
    "umeda-bangboo": ("梅田 BANGBOO", "梅田BANGBOO", "우메다 BANGBOO", "우메다BANGBOO"),
    "nippon-budokan": ("일본 무도관 (니폰 부도칸)", "일본 무도관", "니폰 부도칸", "日本武道館", "Nippon Budokan"),
    "gmo-arena-saitama": ("GMO 아레나 사이타마 (구 사이타마 슈퍼아레나)", "GMO 아레나 사이타마", "GMO아레나 사이타마",
                          "GMOアリーナさいたま", "GMOアリーナさいたま（さいたまスーパーアリーナ）",
                          "사이타마 슈퍼 아레나", "사이타마 슈퍼아레나", "さいたまスーパーアリーナ"),
    "mizuho-paypay-dome-fukuoka": ("미즈호 PayPay 돔 후쿠오카", "미즈호 페이페이 돔 후쿠오카", "미즈호 페이페이 돔",
                                    "후쿠오카 페이페이 돔", "みずほPayPayドーム福岡", "みずほペイペイドーム福岡",
                                    "福岡PayPayドーム", "みずほPayPayドーム"),
    "vantelin-dome-nagoya": ("반테린 돔 나고야", "나고야 돔", "バンテリンドーム ナゴヤ", "バンテリンドームナゴヤ",
                              "ナゴヤドーム"),
    "makuhari-messe": ("마쿠하리 멧세", "마쿠하리멧세", "마쿠하리 이벤트홀", "마쿠하리멧세 이벤트홀",
                       "마쿠하리 멧세 국제전시장 1~11홀·이벤트홀", "마쿠하리 멧세 마쿠하리 이벤트홀",
                       "幕張メッセ", "幕張イベントホール", "幕張メッセ イベントホール",
                       "幕張メッセ 幕張イベントホール", "幕張メッセ 国際展示場1～11ホール・イベントホール",
                       "Makuhari Messe"),
    # ↓ 2026-12-28 추가 도쿄·오사카 라이브하우스 12곳 (venue_guides.json 23→35곳, T-386)
    "shimokitazawa-shangri-la": ("下北沢シャングリラ", "시모키타자와 샹그리라"),
    "shinjuku-marz": ("新宿MARZ", "신주쿠 MARZ", "신주쿠MARZ"),
    "shibuya-star-lounge": ("渋谷Star Lounge", "渋谷Star lounge", "시부야 Star Lounge", "시부야Star lounge"),
    "shibuya-kinmirai-kaikan": ("渋谷近未来会館", "시부야 킨미라이 회관"),
    "ebisu-creato": ("恵比寿CreAto", "에비스 CreAto"),
    "spotify-o-west": ("Spotify O-WEST", "Spotify O-WEST(Shibuya O-WEST)", "O-WEST"),
    "shinsaibashi-clapper": ("心斎橋CLAPPER", "신사이바시CLAPPER", "신사이바시 CLAPPER"),
    "rocktown": ("ROCKTOWN", "阿倍野ROCKTOWN", "阿倍野 ROCKTOWN", "아베노ROCKTOWN", "아베노 ROCKTOWN"),
    "umeda-banana-hall": ("梅田BananaHall", "梅田 BananaHall", "梅田 Banana Hall", "梅田バナナホール", "バナナホール",
                          "우메다BananaHall", "우메다 바나나홀", "BananaHall", "Banana Hall", "梅田バナナホール(BananaHall)"),
    "osaka-ruido": ("OSAKA RUIDO", "大阪RUIDO", "오사카 RUIDO", "大阪RUIDO(OSAKA RUIDO)", "오사카RUIDO(OSAKA RUIDO)"),
    "umeda-zeela": ("梅田 Zeela", "梅田Zeela", "우메다 Zeela", "우메다Zeela"),
    "shinsaibashi-sunhall": ("心斎橋SUNHALL", "心斎橋 SUNHALL", "心斎橋サンホール",
                             "신사이바시SUNHALL", "신사이바시 SUNHALL", "신사이바시 산홀"),
}


def _guide_venue_key(text) -> str:
    return re.sub(r"[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+", "",
                  unicodedata.normalize("NFKC", str(text or "")).lower())


_GUIDE_BY_VENUE_KEY = {_guide_venue_key(n): slug for slug, names in GUIDE_SLUG_VENUES.items() for n in names}


def venue_guide_slug(*names) -> str:
    """회장 이름(후보 여러 개) → venues.html#<slug> (정확 일치만, 없으면 "")."""
    for name in names:
        slug = _GUIDE_BY_VENUE_KEY.get(_guide_venue_key(name))
        if slug:
            return slug
    return ""


# 4번: 🔥 주목 공연 TOP 10 — 가짜 조회수·판매량 없이 '공개된 사실'만으로 점수를 매긴다.
#   · 회장 유형(스타디움 > 돔 > 아레나·대형전시장 > 대형 홀 > 라이브하우스)
#   · 공식 페스티벌 확정 목록(data/idol_festivals.json) 가점
#   · 오늘 기준 임박도 가점(14일 이내 +25 · 30일 +20 · 60일 +12 · 90일 +6)
#   · 같은 아티스트의 여러 날짜·회장은 한 카드로 묶는다(가장 빠른 날짜가 대표 날짜).
_TOP10_TIER_SCORE = {5: 120, 4: 95, 3: 70, 2: 55, 1: 30}
_TOP10_TIER_LABEL = {
    5: ("스타디움", "スタジアム"),
    4: ("돔", "ドーム"),
    3: ("아레나·대형전시장", "アリーナ・大型展示場"),
    2: ("대형 홀", "大ホール"),
    1: ("라이브하우스", "ライブハウス"),
}
_TOP10_STADIUM = ("MUFGスタジアム", "国立競技場", "日産スタジアム", "ZOZOマリンスタジアム",
                  "ヤンマースタジアム", "味の素スタジアム", "エコパスタジアム", "埼玉スタジアム",
                  "豊田スタジアム", "札幌ドーム", "大和ハウス プレミストドーム", "ノエビアスタジアム")
_TOP10_DOME = ("東京ドーム", "京セラドーム", "バンテリンドーム", "みずほPayPayドーム",
               "ベルーナドーム", "ナゴヤドーム", "メットライフドーム")
_TOP10_ARENA = ("さいたまスーパーアリーナ", "GMOアリーナ", "Kアリーナ横浜", "横浜アリーナ",
                "有明アリーナ", "大阪城ホール", "神戸ワールド記念ホール", "国立代々木競技場",
                "GLION ARENA", "IGアリーナ", "マリンメッセ", "ぴあアリーナ", "ららアリーナ",
                "京王アリーナ", "クロコくんホール", "日本ガイシホール", "幕張メッセ",
                "インテックス大阪", "KBSアリーナ")
_TOP10_HALL = ("パシフィコ横浜", "グランキューブ大阪", "フェスティバルホール", "神戸国際会館",
               "ロームシアター京都", "サンケイホール", "福岡市民ホール", "福岡トヨタホール",
               "スカラエスパシオ", "Aichi Sky Expo", "愛知県国際展示場", "神戸メリケンパーク",
               "蘇我スポーツ公園", "ホール")
_PORTAL_TOUR_NOTE = ("전국 아이돌 일정 포털 자동 수집", "아이돌라이브포타루",
                     "全国アイドル日程ポータル自動収集", "アイドルライブポータル",
                     "출처: ", "出典：")
_DAY_SUFFIX_KO = re.compile(r"\s+(?:오사카|도쿄|나고야|후쿠오카|삿포로|요코하마|고베|사이타마|치바|교토|오키나와)\s*\d+\s*(?:일차|일|부|니치메)?\s*$")
_DAY_SUFFIX_JA = re.compile(r"\s+(?:大阪|東京|名古屋|福岡|札幌|横浜|神戸|さいたま|千葉|京都|沖縄)\s*\d+\s*(?:日目|日|部)?\s*$")
TOP10_CRITERIA_KO = (
    "일본 국내 회장에서 열리는 공연 중 오늘 이후 일정만 대상으로 해요(서울·부산 K-POP 일정 제외).",
    "회장 규모로 기본 점수를 매겨요: 스타디움 120 · 돔 95 · 아레나·대형전시장 70 · 대형 홀 55 · 라이브하우스 30.",
    "공식 페스티벌 확정 목록(data/idol_festivals.json)에 있으면 +25.",
    "오늘 기준 임박도 가점: 14일 이내 +25 · 30일 이내 +20 · 60일 이내 +12 · 90일 이내 +6.",
    "같은 아티스트의 여러 날짜·회장은 한 카드로 묶고, 가장 빠른 날짜를 대표 날짜로 써요.",
    "조회수·판매량 같은 수치는 일절 쓰지 않아요. 점수는 위 공개 규칙으로만 계산해요.",
)
TOP10_CRITERIA_JA = (
    "日本国内の会場で開かれる公演のうち、本日以降の日程だけが対象です（ソウル・釜山のK-POP日程は除く）。",
    "会場規模で基本点を付けます：スタジアム 120・ドーム 95・アリーナ・大型展示場 70・大ホール 55・ライブハウス 30。",
    "公式フェスティバル確定リスト（data/idol_festivals.json）に掲載なら +25。",
    "本日からの直近度ボーナス：14日以内 +25・30日以内 +20・60日以内 +12・90日以内 +6。",
    "同じアーティストの複数日程・会場は1枚にまとめ、最も早い日を代表日として表示します。",
    "再生数・販売数などの数字は一切使いません。点数は上記の公開ルールだけで計算します。",
)


def top10_venue_tier(venue: str):
    """회장 이름 → (tier 1~5, key). 공식 회장 이름에 보이는 유형 키워드만 본다."""
    v = unicodedata.normalize("NFKC", str(venue or ""))
    if any(k in v for k in _TOP10_STADIUM):
        return 5, "stadium"
    if "東京ドームシティ" not in v and any(k in v for k in _TOP10_DOME):
        return 4, "dome"
    if any(k in v for k in _TOP10_ARENA):
        return 3, "arena"
    if any(k in v for k in _TOP10_HALL):
        return 2, "hall"
    return 1, "live"


def top10_group_key(artist: str, fallback: str = "") -> str:
    """같은 아티스트의 날짜·회차 표기를 지운 묶음 키(예: 大阪 1日目 / 2日目 → 같은 키)."""
    key = _norm_name(artist or "")
    key = re.sub(r"(?:\d+日目|第\d+日|\d+部|day\d+)", "", key)
    key = re.sub(r"\d+", "", key)
    return key or str(fallback)


def load_festival_ids() -> set:
    try:
        doc = load_json(FESTIVALS_PATH)
        return {str(e.get("id")) for e in (doc.get("events") or []) if isinstance(e, dict) and e.get("id")}
    except Exception:  # noqa: BLE001 - 페스티벌 목록이 없어도 TOP 10 은 계산한다
        return set()


def promo_excluded_team_keys(teams_doc) -> set:
    """랭킹·홍보 제외 팀(excludeFromRanking·excludeFromPromotion) → top10 묶음 키 집합.

    2026-12-29 유키 제안·세나님 동의(#113668): 天神娘(초등학생 5인 유닛)처럼 랭킹과 홍보 노출에서
    빼야 하는 팀은 프로필·팀 행에 flag 를 달고, 주목 공연 TOP 10 · 이달의 신인 같은 홍보 목록에서도 뺀다.
    """
    keys = set()
    for t in (teams_doc or {}).get("teams") or []:
        if not isinstance(t, dict):
            continue
        if t.get("excludeFromPromotion") is True or t.get("excludeFromRanking") is True:
            nm = str(t.get("name") or "").strip()
            if nm:
                keys.add(top10_group_key(nm))
                k = _norm_name(nm)
                if k:
                    keys.add(k)
    return keys


# 2027-01-02 — 팝업스토어(굿즈 판매·럭키찬스 등)는 '공연'이 아니다 → 주목 공연 TOP 10 대상에서 뺀다.
#   같은 아티스트의 실제 공연과 한 카드로 묶이면서 대표 날짜·회장이 팝업으로 바뀌는 것을 막는다
#   (예: Stray Kids WINTER POPUP STORE 2027 → Stray Kids 월드투어 카드).
_TOP10_POPUP_STORE_RE = re.compile(r"(pop[\s\-]?up|팝업|ポップアップ)", re.I)


def is_popup_store_event(ev: dict) -> bool:
    """팝업스토어 이벤트인가 — 제목에 POPUP·POP-UP·팝업·ポップアップ. 주목 공연 TOP 10 에서 뺀다."""
    if not isinstance(ev, dict):
        return False
    text = " ".join(str(ev.get(k) or "") for k in ("tour", "tourKo", "tourJa", "title", "titleKo", "titleJa"))
    return bool(_TOP10_POPUP_STORE_RE.search(text))


def build_top10_doc(events: list, today: datetime.date, festival_ids=None,
                    limit: int = 10, now: datetime.datetime = None, exclude_keys=None) -> dict:
    """🔥 주목 공연 TOP 10 — planner 레코드(KO/JA 분리된 공개 정보)에서 공개 규칙으로 자동 선정.

    exclude_keys: 홍보 제외 팀 키(promo_excluded_team_keys) — 해당 팀 묶음은 선정에서 뺀다.
    """
    if festival_ids is None:
        festival_ids = load_festival_ids()
    exclude_keys = set(exclude_keys or ())
    today_s = today.isoformat()
    groups = {}
    for ev in events or []:
        if not isinstance(ev, dict) or ev.get("region") == "korea":
            continue
        if is_popup_store_event(ev):
            continue                          # 팝업스토어는 공연이 아니다 — 주목 공연 TOP 10 제외
        start = str(ev.get("start") or "")
        end = str(ev.get("end") or start)
        if not start:
            continue
        if now is not None:
            if oshiste_event_end.ended_by_now(ev, now):
                continue
        elif oshiste_event_end.ended_before_day(ev, today):
            continue
        gk = top10_group_key(ev.get("artistJa") or ev.get("artistKo") or "", ev.get("id") or "")
        if gk in exclude_keys or _norm_name(ev.get("artistJa") or ev.get("artistKo") or "") in exclude_keys:
            continue                          # 랭킹·홍보 제외 팀 — 주목 공연 TOP 10 에서도 뺀다
        groups.setdefault(gk, []).append(ev)
    ranked = []
    for gk, items in groups.items():
        items = sorted(items, key=lambda e: (str(e.get("start") or ""), str(e.get("id") or "")))
        primary = items[0]
        tier, tier_key, tier_ev = 0, "live", primary
        for e in items:
            t, k = top10_venue_tier(e.get("venueJa") or e.get("venueKo") or "")
            if t > tier:
                tier, tier_key, tier_ev = t, k, e
        try:
            days = (datetime.date.fromisoformat(primary["start"]) - today).days
        except ValueError:
            continue
        is_fest = any(str(e.get("id") or "") in festival_ids for e in items)
        score = _TOP10_TIER_SCORE.get(tier, 30)
        t_ko, t_ja = _TOP10_TIER_LABEL.get(tier, _TOP10_TIER_LABEL[1])
        reasons_ko = [("%s 회장 · %s" % (t_ko, tier_ev.get("venueKo") or "")) if tier >= 2 else ("%s 회장" % t_ko)]
        reasons_ja = [("%s会場・%s" % (t_ja, tier_ev.get("venueJa") or "")) if tier >= 2 else ("%s会場" % t_ja)]
        if is_fest:
            score += 25
            reasons_ko.append("공식 페스티벌 확정 일정")
            reasons_ja.append("公式フェスティバル確定日程")
        if days <= 14:
            score += 25; reasons_ko.append("14일 이내 임박"); reasons_ja.append("14日以内・直前")
        elif days <= 30:
            score += 20; reasons_ko.append("30일 이내"); reasons_ja.append("30日以内")
        elif days <= 60:
            score += 12; reasons_ko.append("60일 이내"); reasons_ja.append("60日以内")
        elif days <= 90:
            score += 6; reasons_ko.append("90일 이내"); reasons_ja.append("90日以内")
        artist_ko = primary.get("artistKo") or ""
        artist_ja = primary.get("artistJa") or ""
        tour_ko = primary.get("tourKo") or ""
        tour_ja = primary.get("tourJa") or ""
        if any(n in tour_ko or n in tour_ja for n in _PORTAL_TOUR_NOTE):
            # 포털 자동 수집 카드는 artist 칸에 공연명이 통째로 들어 있다 → 끝의 지역·회차 표기만 덜어낸다.
            artist_ko = _DAY_SUFFIX_KO.sub("", artist_ko).strip() or artist_ko
            artist_ja = _DAY_SUFFIX_JA.sub("", artist_ja).strip() or artist_ja
            tour_ko, tour_ja = "", ""
        dates = [{
            "eventId": e.get("id") or "",
            "start": e.get("start") or "",
            "end": e.get("end") or e.get("start") or "",
            "venueKo": e.get("venueKo") or "",
            "venueJa": e.get("venueJa") or "",
            "guideSlug": venue_guide_slug(e.get("venueKo"), e.get("venueJa")),
        } for e in items]
        row = {
            "groupKey": gk,
            "eventId": primary.get("id") or "",
            "artistKo": artist_ko, "artistJa": artist_ja,
            "tourKo": tour_ko, "tourJa": tour_ja,
            "start": primary.get("start") or "",
            "end": primary.get("end") or primary.get("start") or "",
            "venueKo": primary.get("venueKo") or "", "venueJa": primary.get("venueJa") or "",
            "regionKo": primary.get("regionKo") or "", "regionJa": primary.get("regionJa") or "",
            "t0": primary.get("t0") or "", "t1": primary.get("t1") or "",
            # 자정 넘김 공연의 실제 종료 시각(JST) — top.html D-day 라벨이 '종료'로 오인하지 않게
            "endAt": oshiste_event_end.effective_end_iso(primary),
            "detailUrl": primary.get("detailUrl") or "",
            "map": primary.get("map") or "",
            "guideSlug": venue_guide_slug(primary.get("venueKo"), primary.get("venueJa"))
                         or venue_guide_slug(tier_ev.get("venueKo"), tier_ev.get("venueJa")),
            "tier": tier, "tierKey": tier_key, "tierKo": t_ko, "tierJa": t_ja,
            "festival": is_fest,
            "daysUntil": days,
            "score": score,
            "reasonsKo": reasons_ko, "reasonsJa": reasons_ja,
            "dates": dates,
        }
        # JSON-LD offers·organizer 에 쓸 실제 데이터(예매 링크·최저 가격·공식 URL)가 있으면 그대로 잇는다.
        for key in ("ticketUrl", "priceJpy", "organizerUrl", "organizerName", "validFrom", "soldOut",
                    "ticketInStock", "t1Verified"):
            if primary.get(key) not in (None, ""):
                row[key] = primary[key]
        ranked.append(row)
    ranked.sort(key=lambda r: (-r["score"], r["start"], r["groupKey"]))
    top = []
    for i, row in enumerate(ranked[:limit], 1):
        rec = {"rank": i}
        rec.update(row)
        top.append(rec)
    return {
        "schema": 1,
        "generatedAt": (now or datetime.datetime.now(JST)).isoformat(timespec="seconds"),
        "today": today_s,
        "count": len(top),
        "candidates": len(ranked),
        "criteriaKo": list(TOP10_CRITERIA_KO),
        "criteriaJa": list(TOP10_CRITERIA_JA),
        "events": top,
    }


def _public_scan_text(text: str) -> str:
    """공개 안전 가드 검사용 문자열. JSON 문서의 집계 블록(counts·summary)은 빼고 본다.

    집계값(예: 성별 미분류 팀 수 'null': 805)이 호실 번호 패턴 702·705·802·803·805 와
    우연히 같아도 방 번호 누설이 아니므로 오탐하지 않는다.
    """
    head = text.lstrip()
    if not head.startswith("{"):
        return text
    try:
        doc = json.loads(text)
    except Exception:  # noqa: BLE001 - JSON 이 아니면 원문 그대로 검사
        return text
    if not isinstance(doc, dict) or not any(k in doc for k in ("counts", "summary")):
        return text
    doc = {k: v for k, v in doc.items() if k not in ("counts", "summary")}
    return json.dumps(doc, ensure_ascii=False, indent=1)


def public_safety_violations(text: str) -> list:
    hits = []
    # 퍼센트 인코딩된 공유 URL 문구(예: '쇼홀2' → quote() '%ED%99%80' + '2' = '802')가 호실 번호
    # 패턴과 우연히 겹치는 오탐(2026-12-29 CI — 도쿄게이주츠극장 시어터우에스토(쇼홀2) 공유링크)을
    # 피하려고, 사람이 읽는 텍스트로 퍼센트 디코드한 뒤 검사한다.
    for m in _ROOM_NO.finditer(unquote(_public_scan_text(text))):
        hits.append("room-number")
        break
    if _ICS_TRACE.search(text):
        hits.append("ical-trace")
    return hits


# --------------------------------------------------------------------------- main

def choose_source(env_value: str) -> str:
    value = (env_value or "auto").strip().lower()
    if value not in ("auto", "ics", "csv"):
        raise SourceError("unknown IDOL_SOURCE %r" % value)
    if value == "auto":
        return "ics" if (os.environ.get("GOOGLE_SA_JSON") or "").strip() else "csv"
    return value


def write_if_changed(path: str, content: str) -> bool:
    try:
        with open(path, encoding="utf-8") as handle:
            if handle.read() == content:
                return False
    except FileNotFoundError:
        pass
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(content)
    os.replace(tmp, path)
    return True


def _gate_age_minutes(now: datetime.datetime):
    """직전 생성 시각(data/idol_availability.json 의 generatedAt) 이후 몇 분인지."""
    try:
        doc = load_json(OUT_JSON)
        prev = datetime.datetime.fromisoformat(doc.get("generatedAt") or "")
        if prev.tzinfo is None:
            prev = prev.replace(tzinfo=JST)
        return (now - prev).total_seconds() / 60.0
    except Exception:
        return None


def inputs_hash() -> str:
    """수동 일정·템플릿·방 설정이 바뀌었는지 가르는 짧은 지문(게이트 무시용).

    해시 16진수 문자열이 공개 안전 가드의 호실 번호 패턴과
    우연히 겹치면 출력이 가드에 막히므로, 겹치지 않을 때까지 소금을 더해 다시 해시한다.
    """
    digest = hashlib.sha256()
    for path in (EVENTS_PATH, TEMPLATE_PATH, CONFIG_PATH, USER_EVENTS_PATH, KOREA_EVENTS_PATH, H1_EVENTS_PATH):
        try:
            with open(path, "rb") as handle:
                digest.update(handle.read())
        except OSError:
            pass
    base = digest.hexdigest()
    h = base[:16]
    salt = 0
    while _ROOM_NO.search(h):
        salt += 1
        h = hashlib.sha256((base + ":salt%d" % salt).encode("ascii")).hexdigest()[:16]
    return h


def _gate_input_hash():
    try:
        return load_json(OUT_JSON).get("inputHash")
    except Exception:
        return None


def main(argv=None) -> int:
    try:
        now = datetime.datetime.now(JST)
        today = now.date()
        updated = now.strftime("%Y-%m-%d %H:%M JST")
        dry = os.environ.get("DRY_RUN", "") == "1"
        # 🔁 크레딧 0 프로필 자동 병합 — sync_team_profiles.py 가 `data/team_profiles_state/` 에 쌓은
        #    '확실한 공식 프로필/SNS'만 라이브(`data/idol_team_profiles.json` · `assets/teams/`)로 옮긴다.
        #    보호(키즈 3팀 · Cocotte · 금지 출처 · 동명이인/충돌) 가드는 `scripts/oshiste_auto_merge.py`.
        #    GitHub App 에 workflows 권한이 없어 워크플로는 못 고치므로, 5분 Sheet Sync 의 이 스텝이
        #    이어받아 `git add -A` 로 커밋·푸시한다. 병합이 있었으면 25분 게이트를 건너뛰고 페이지를 다시 만든다.
        auto_merged = 0
        if not dry and os.environ.get("OSHISTE_AUTO_MERGE", "1").strip() != "0":
            try:
                import oshiste_auto_merge as _auto_merge
                _am = _auto_merge.apply_staged(BASE)
                auto_merged = len(_am.get("merged") or [])
                print("AUTO_MERGE merged=%d held=%d changed=%s" % (
                    auto_merged, len(_am.get("held") or []), _am.get("changed")))
            except Exception as exc:  # noqa: BLE001 — 자동 병합 실패가 메인 동기화를 막지 않는다
                print("AUTO_MERGE error %s" % type(exc).__name__)
        # 🆔 불변 teamId 레지스트리(0크레딧 · 2027-01-02 Phase 1 설계안) — 팀 정체성 SSOT data/team_ids.json.
        #    auto_merge 가 새 프로필 행을 넣었으면 그 키까지 여기서 등록된다. 기존에 발급한 teamId 는 절대 다시 계산하지 않는다.
        #    파생 파일 teamId 백필(멱등)까지 같이 — 어떤 경로로든 빠진 teamId 를 자동 복구한다.
        if not dry:
            try:
                _ti = build_team_ids.build(BASE, now)
                print("TEAM_IDS count=%d added=%d changed=%s" % (
                    _ti["count"], _ti["added"], str(_ti["changed"]).lower()))
            except Exception as exc:  # noqa: BLE001 — 레지스트리 갱신 실패가 메인 동기화를 막지 않는다
                print("TEAM_IDS error %s" % type(exc).__name__)
        # 🔎 크레딧 0 신규 SNS 개설 감지 1차 스캔 — 2027 5원칙 ⑤(매월 1일 12:00 JST) 몫을 미리 공개 HTML 로
        #    스캔해 `data/targets/new_sns_scan.json`(리포트·스테이징)에 남긴다. 월 25일경~ 다음 달 사이클을
        #    시작하고(매월 1일 Apps Script 티켓 발급 전에 끝나게), 게이트·예산·재개 상태는 모듈 안에서 관리한다.
        #    워크플로가 이어서 `git add -A` 로 커밋·푸시하므로 별도 워크플로 수정이 필요 없다.
        if not dry and os.environ.get("OSHISTE_NEW_SNS_SCAN", "1").strip() != "0":
            try:
                import oshiste_new_sns_scan as _new_sns
                _ns = _new_sns.maybe_run(BASE)
                if _ns:
                    print("NEW_SNS_SCAN status=%s month=%s units=%s/%s confirmed=%d conflicts=%d" % (
                        _ns.get("status"), _ns.get("month"), _ns.get("unitsDone"), _ns.get("unitsTotal"),
                        len(_ns.get("confirmed") or []), len(_ns.get("conflicts") or [])))
            except Exception as exc:  # noqa: BLE001 — 스캔 실패가 메인 동기화를 막지 않는다
                print("NEW_SNS_SCAN error %s" % type(exc).__name__)
        # 🔗 멤버 SNS URL 자동 동기화(0크레딧 · 2027-01-02 Phase 2 · 오늘 `란` 사고의 구조적 0건)
        #    idol_member_sns 실측(IG/TT > 0)이 있는데 memberProfiles 에 URL 이 빈 칸인 멤버를 채운다.
        #    빈 칸만 · 보호/충돌/죽은 링크/제거 핸들 스킵 · 이미 값 있으면 절대 덮지 않는다(member_sns_url_sync.py).
        #    같은 5분 실행 안에서 프로필 → idol_teams → idol_teams_web 까지 한 번에 반영된다(워크플로 수정 불필요).
        #    환경변수 OSHISTE_MEMBER_SNS_URL_SYNC=0 으로 끈다(기본 1).
        sns_url_changed = False
        if not dry and os.environ.get("OSHISTE_MEMBER_SNS_URL_SYNC", "1").strip() != "0":
            try:
                import member_sns_url_sync as _member_sns_sync
                _ms = _member_sns_sync.run(BASE, apply=True)
                sns_url_changed = bool(_ms.get("applied"))
                print("MEMBER_SNS_URL_SYNC filled_ig=%d filled_tt=%d rows=%d members=%d teams=%d conflicts=%d skipped=%d missing_after=%s changed=%s" % (
                    _ms["filled"]["instagram"], _ms["filled"]["tiktok"], _ms["rows"], _ms["members"], _ms["teams"],
                    len(_ms["conflicts"]), _ms["skippedCount"], _ms.get("missingAfter"),
                    str(_ms.get("changed")).lower()))
            except Exception as exc:  # noqa: BLE001 — URL 동기화 실패가 메인 동기화를 막지 않는다
                print("MEMBER_SNS_URL_SYNC error %s" % type(exc).__name__)
        cur_hash = inputs_hash()

        try:
            gate = int(os.environ.get("IDOL_GATE_MINUTES", "25"))
        except ValueError:
            gate = 25
        if gate > 0 and not dry and os.environ.get("IDOL_FORCE", "") != "1" and not auto_merged and not sns_url_changed:
            age = _gate_age_minutes(now)
            if age is not None and 0 <= age < gate:
                if _gate_input_hash() == cur_hash:
                    print("IDOL_STAY deferred gate age=%.1f min (< %d)" % (age, gate))
                    # 페이지를 다시 만들지 않아도 데이터가 바뀐 페이지의 sitemap lastmod 는 맞춘다.
                    if oshiste_sitemap.sync_sitemap(today):
                        print("SITEMAP lastmod updated")
                    return 0
                print("IDOL_STAY gate bypass: inputs changed")

        cfg = load_json(CONFIG_PATH)
        rooms = load_rooms(cfg)
        events_doc = load_json(EVENTS_PATH)
        curated = events_doc.get("events") or []
        if not curated:
            raise SourceError("data/idol_events.json has no events")
        template = open(TEMPLATE_PATH, encoding="utf-8").read()

        # 라이브하우스 공식 스케줄 자동 수집(기본 켜짐). 실패해도 수동 일정으로 계속 간다.
        auto_events = []
        auto_report = {"status": "off"}
        if os.environ.get("IDOL_USE_SNAPSHOT", "").strip() == "1":
            # 오프라인 재생성: 네트워크 수집 없이 저장된 자동 수집 스냅샷(data/idol_events_auto.json)을 그대로 쓴다.
            auto_events = load_auto_events()
            auto_report = {"status": "snapshot", "entries": len(auto_events)}
            print("IDOL_LIVEHOUSE status=snapshot entries=%d" % len(auto_events))
        elif os.environ.get("IDOL_LIVEHOUSE", "1").strip() != "0":
            prev_auto = load_auto_events()
            auto_events, auto_report = collect_livehouse_auto(curated, today, now, prev_events=prev_auto)
            print("IDOL_LIVEHOUSE status=%s pages_ok=%d pages_failed=%d entries=%d kept=%d dropped_past=%d dropped_curated=%d dropped_same=%d" % (
                auto_report.get("status"), auto_report.get("pages_ok", 0), auto_report.get("pages_failed", 0),
                auto_report.get("entries", 0), auto_report.get("kept", 0), auto_report.get("dropped_past", 0),
                auto_report.get("dropped_curated", 0), auto_report.get("dropped_same", 0)))
            if livehouse_collection_degraded(auto_report, prev_auto, auto_events):
                # 부분 수집 실패 가드 — 직전 스냅샷을 유지해 라이브하우스 일정이 통째로 사라지지 않게 한다.
                print("IDOL_LIVEHOUSE degraded pages_ok=%s pages_failed=%s collected=%d prev=%d -> fallback previous" % (
                    auto_report.get("pages_ok", 0), auto_report.get("pages_failed", 0),
                    len(auto_events), len(prev_auto)))
                auto_events = prev_auto
                auto_report = {"status": "snapshot", "entries": len(auto_events), "degraded_fallback": True,
                               "pages_ok": auto_report.get("pages_ok", 0), "pages_failed": auto_report.get("pages_failed", 0)}
            if auto_report.get("status") == "ok":
                print("IDOL_DETAIL cached=%d fetched=%d failed=%d" % (
                    auto_report.get("detail_cached", 0), auto_report.get("detail_fetched", 0),
                    auto_report.get("detail_failed", 0)))
            if auto_report.get("status") != "ok":
                if auto_report.get("errors"):
                    print("IDOL_LIVEHOUSE errors=" + "; ".join(auto_report["errors"][:4]))
                auto_events = load_auto_events()
                print("IDOL_LIVEHOUSE fallback previous=%d" % len(auto_events))
        # 전국 집계 포털(오사카 우선) — 12시간 캐시. 25분 게이트마다 긁지 않는다.
        portal_events, portal_report, portal_text = ([], {"status": "off"}, None)
        if os.environ.get("IDOL_PORTAL", "1").strip() != "0":
            try:
                portal_events, portal_report, portal_text = load_portal_events(today, now, dry=dry)
                print("IDOL_PORTAL status=%s sources=%s records=%d unique=%d dup=%d events_now=%d" % (
                    portal_report.get("status"),
                    ",".join("%s:%s" % (k, (v or {}).get("records", "?"))
                             for k, v in (portal_report.get("sources") or {}).items()),
                    portal_report.get("records_total", portal_report.get("unique_events", 0)),
                    portal_report.get("unique_events", 0),
                    portal_report.get("duplicates_removed", 0),
                    len(portal_events)))
            except Exception as exc:  # noqa: BLE001 - 포털 실패는 수동·라이브하우스 일정만으로 계속
                print("IDOL_PORTAL error %s" % type(exc).__name__)
                portal_events, portal_report, portal_text = [], {"status": "error"}, None

        events, merge_report = merge_all_events(curated, auto_events, portal_events)
        print("IDOL_MERGE portal_kept=%d portal_dropped=%d total=%d" % (
            merge_report["portal_kept"], merge_report["portal_dropped"], len(events)))
        # 수집 제외 팀(9時間1500円) 단독공연은 어느 경로에서 들어왔든 여기서도 뺀다(재발 방지 가드).
        events, dropped_excluded_team, _excl_lineup = drop_excluded_team_events(events)
        if dropped_excluded_team:
            print("IDOL_EXCLUDED_TEAM dropped=%d total=%d" % (dropped_excluded_team, len(events)))
        # 공식 확인값 수동 보강(4개 회장 서킷 등) — 자동 수집분을 제자리에서 덮어쓴다(스냅샷 경로 포함).
        patched_fields = apply_event_patches(events)
        if patched_fields:
            print("IDOL_EVENT_PATCH patched=%d" % patched_fields)
        # 중복 쌍 정리 — 어느 경로로 들어왔든 남기지 않기로 한 중복 id 는 여기서도 뺀다.
        events, dropped_dup_events = drop_duplicate_events(events)
        events, dropped_alias_dup = dedupe_alias_duplicate_events(events)
        dropped_dup_events += len(dropped_alias_dup)
        if dropped_dup_events:
            print("IDOL_DUP_EVENTS dropped=%d total=%d" % (dropped_dup_events, len(events)))
        # 입장권이 아닌 카드(모금·응모·특전企划) — 어느 경로로 들어왔든 공연 카드로 세우지 않는다.
        events, dropped_non_admission = drop_non_admission_events(events)
        if dropped_non_admission:
            print("IDOL_NON_ADMISSION dropped=%d total=%d" % (dropped_non_admission, len(events)))
        # 휴업·휴관·운영 안내문 카드 — 어느 경로로 들어왔든 공연 카드로 세우지 않는다(2027-01-01 DESEO 재발 방지).
        events, dropped_notice = drop_notice_events(events)
        if dropped_notice:
            print("IDOL_NOTICE_EVENT dropped=%d total=%d" % (dropped_notice, len(events)))
        # 팬 제보(반영済) 공연 — 운영이 확인한 것만. 실패해도 기본 일정은 그대로.
        user_report = {"user_kept": 0, "user_dropped": 0}
        if os.environ.get("IDOL_USER_EVENTS", "1").strip() != "0":
            try:
                user_events = load_user_events(today)
                if user_events:
                    events, user_report = merge_user_events(events, user_events)
            except Exception as exc:  # noqa: BLE001 - 제보 파일 문제로 페이지 전체가 멈추지 않게
                print("IDOL_USER error %s" % type(exc).__name__)
        print("IDOL_USER kept=%d dropped=%d total=%d" % (
            user_report["user_kept"], user_report["user_dropped"], len(events)))
        # 🇰🇷 서울·부산 K-POP 시범 일정 — data/idol_korea_events.json. nook=false·region=korea → availability na.
        korea_report = {"korea_kept": 0, "korea_dropped": 0}
        if os.environ.get("IDOL_KOREA_EVENTS", "1").strip() != "0":
            try:
                korea_events = load_korea_events(today, now=now)
                if korea_events:
                    events, korea_report = merge_korea_events(events, korea_events)
            except Exception as exc:  # noqa: BLE001 - 시범 목록 문제로 페이지 전체가 멈추지 않게
                print("IDOL_KOREA error %s" % type(exc).__name__)
        print("IDOL_KOREA kept=%d dropped=%d total=%d" % (
            korea_report["korea_kept"], korea_report["korea_dropped"],
            sum(1 for e in events if _is_korea_event(e))))
        # 🇰🇷 한국 K-POP 자동 수집분 — Ticketlink·NOL(인터파크)·NOL World·KSPO 올림픽공원·INSPIRE Arena.
        # 24시간 TTL 캐시(data/idol_korea_auto.json)가 신선하면 네트워크 없이 재사용하고,
        # 손 큐레이션 정본(data/idol_korea_events.json)과 티켓 ID·팀 별칭·날짜·회장으로 중복을 거른다.
        korea_auto_report = {"korea_auto_kept": 0, "korea_auto_dropped": 0}
        korea_auto_text = None
        if os.environ.get("IDOL_KOREA_AUTO", "1").strip() != "0":
            try:
                import idol_korea_sources as _kr_src
                korea_auto_events, kr_auto_rep, korea_auto_text = _kr_src.load_korea_auto(
                    today, now, KOREA_AUTO_PATH,
                    force=os.environ.get("IDOL_KOREA_AUTO_FORCE", "") == "1", dry=dry)
                if korea_auto_events:
                    events, korea_auto_report = _kr_src.merge_korea_auto_events(
                        events, korea_auto_events, today)
                print("IDOL_KOREA_AUTO status=%s sources=%s kept=%d dropped=%d total=%d" % (
                    kr_auto_rep.get("status"),
                    ",".join("%s:%s" % (k, (v or {}).get("accepted", "?"))
                             for k, v in (kr_auto_rep.get("sources") or {}).items()
                             if isinstance(v, dict)),
                    korea_auto_report["korea_auto_kept"], korea_auto_report["korea_auto_dropped"],
                    sum(1 for e in events if _is_korea_event(e))))
            except Exception as exc:  # noqa: BLE001 - 자동 수집 실패는 기존 일정으로 계속
                print("IDOL_KOREA_AUTO error %s" % type(exc).__name__)
        # 2027년 2~6월 확정 대형 공연 110건 — data/idol_2027_h1_events.json.
        h1_report = {"h1_kept": 0, "h1_dropped": 0}
        if os.environ.get("IDOL_H1_EVENTS", "1").strip() != "0":
            try:
                h1_events = load_h1_events(today, now=now)
                if h1_events:
                    events, h1_report = merge_h1_events(events, h1_events)
            except Exception as exc:  # noqa: BLE001 - 묶음 문제로 페이지 전체가 멈추지 않게
                print("IDOL_H1 error %s" % type(exc).__name__)
        print("IDOL_H1 kept=%d dropped=%d total=%d" % (
            h1_report["h1_kept"], h1_report["h1_dropped"], len(events)))
        # 2026년 12월~2027년 6월 확정 페스티벌 39건 — data/idol_festivals.json (format="fes" 명시).
        festivals_report = {"festivals_kept": 0, "festivals_dropped": 0}
        if os.environ.get("IDOL_FESTIVALS_EVENTS", "1").strip() != "0":
            try:
                festival_events = load_festivals_events(today, now=now)
                if festival_events:
                    events, festivals_report = merge_festivals_events(events, festival_events)
            except Exception as exc:  # noqa: BLE001 - 묶음 문제로 페이지 전체가 멈추지 않게
                print("IDOL_FESTIVALS error %s" % type(exc).__name__)
        print("IDOL_FESTIVALS kept=%d dropped=%d total=%d" % (
            festivals_report["festivals_kept"], festivals_report["festivals_dropped"], len(events)))

        # 🆓 무료 라이브(free-live) 단독 실행·결정성 테스트와 같은 '원본 요금'을 쓰도록 —
        #    소스별 보강(캐시의 가격·당일권 주입) 전의 포털 이벤트 사본을 남겨 둔다.
        #    (보강은 events 와 같은 dict 를 제자리에서 바꾸므로 사본이 없으면 free-live HTML 에만
        #     보강 가격이 실려, 체크인된 원본 JSON(idol_portal_events.json)으로 재현할 수 없게 된다.)
        free_live_portal_raw = [dict(ev) for ev in portal_events]
        # TicketDive 공식 상세의 일반 선착 판매 개시일(startApply)로 ticketSaleStart(validFrom) 보강 +
        # 판매 회차(ticketSales)·당일권(워크인) 근거 보강.
        # - ticketSaleStart 는 추첨(lottery) 시작일은 쓰지 않는다. 캐시 24시간·회당 예산까지만 상세 요청.
        td_cache_text = None
        tiget_cache_text = None
        lp_enrich_text = None
        td_cache_path = os.path.join(BASE, "data", "idol_ticketdive_cache.json")
        tiget_cache_path = os.path.join(BASE, "data", "idol_tiget_cache.json")
        lp_cache_path = os.path.join(BASE, "data", "idol_livepocket_cache.json")
        if os.environ.get("IDOL_TICKETDIVE_ENRICH", "1").strip() != "0":
            try:
                import idol_extra_sources as _extra_td
                try:
                    td_budget = int(os.environ.get("IDOL_TD_ENRICH_BUDGET", "20") or 20)
                except ValueError:
                    td_budget = 20
                td_rep, td_cache_text = _extra_td.apply_ticketdive_enrichment(
                    events, today, now, td_cache_path, budget=td_budget,
                    days=portal_long_horizon_days(today))
                print("IDOL_TD_ENRICH enriched=%d fetched=%d failed=%d sales=%d walkin=%d/%d/%d" % (
                    td_rep.get("enriched", 0), td_rep.get("fetched", 0), td_rep.get("failed", 0),
                    td_rep.get("sales", 0), td_rep.get("walkin_ok", 0), td_rep.get("walkin_ng", 0),
                    td_rep.get("walkin_unknown", 0)))
            except Exception as exc:  # noqa: BLE001 - 보강 실패는 기존 일정으로 계속
                print("IDOL_TD_ENRICH error %s" % type(exc).__name__)
                td_cache_text = None
        # TIGET 상세 JSON-LD (offers.validFrom·Event.description) — 판매 일정·당일권 근거 보강.
        if os.environ.get("IDOL_TIGET_ENRICH", "1").strip() != "0":
            try:
                import idol_extra_sources as _extra_tg
                try:
                    tg_budget = int(os.environ.get("IDOL_TIGET_ENRICH_BUDGET", "15") or 15)
                except ValueError:
                    tg_budget = 15
                tg_rep, tiget_cache_text = _extra_tg.apply_tiget_enrichment(
                    events, today, now, tiget_cache_path, budget=tg_budget,
                    days=portal_long_horizon_days(today))
                print("IDOL_TG_ENRICH enriched=%d fetched=%d failed=%d sales=%d walkin=%d/%d/%d" % (
                    tg_rep.get("enriched", 0), tg_rep.get("fetched", 0), tg_rep.get("failed", 0),
                    tg_rep.get("sales", 0), tg_rep.get("walkin_ok", 0), tg_rep.get("walkin_ng", 0),
                    tg_rep.get("walkin_unknown", 0)))
            except Exception as exc:  # noqa: BLE001 - 보강 실패는 기존 일정으로 계속
                print("IDOL_TG_ENRICH error %s" % type(exc).__name__)
                tiget_cache_text = None
        # LivePocket 상세 「受付・チケット情報」 — 판매 일정·당일권 근거 보강.
        if os.environ.get("IDOL_LIVEPOCKET_ENRICH", "1").strip() != "0":
            try:
                import idol_extra_sources as _extra_lp
                try:
                    lp_budget = int(os.environ.get("IDOL_LP_ENRICH_BUDGET", "20") or 20)
                except ValueError:
                    lp_budget = 20
                lp_rep, lp_enrich_text = _extra_lp.apply_livepocket_enrichment(
                    events, today, now, lp_cache_path, budget=lp_budget,
                    days=portal_long_horizon_days(today))
                print("IDOL_LP_ENRICH enriched=%d fetched=%d failed=%d sales=%d walkin=%d/%d/%d" % (
                    lp_rep.get("enriched", 0), lp_rep.get("fetched", 0), lp_rep.get("failed", 0),
                    lp_rep.get("sales", 0), lp_rep.get("walkin_ok", 0), lp_rep.get("walkin_ng", 0),
                    lp_rep.get("walkin_unknown", 0)))
            except Exception as exc:  # noqa: BLE001 - 보강 실패는 기존 일정으로 계속
                print("IDOL_LP_ENRICH error %s" % type(exc).__name__)
                lp_enrich_text = None
        # 공연 가격·메모(공식 스케줄에서 옮긴 값)의 명확한 당일권 문구 — 소스별 보강에서 아직 모르는 경우만.
        # 근거가 없으면 아무것도 넣지 않는다(기본값 unknown).
        if os.environ.get("IDOL_WALKIN_PRICE_FALLBACK", "1").strip() != "0":
            try:
                import idol_extra_sources as _extra_walk
                filled = 0
                for ev in events:
                    if isinstance(ev, dict) and str(ev.get("walkIn") or "unknown") == "unknown":
                        wst, wja, wko = _extra_walk.walkin_from_text(
                            ev.get("price"), ev.get("price_ja"), ev.get("ticketNote"), ev.get("ticketNoteJa"))
                        if wst != "unknown":
                            ev["walkIn"], ev["walkInNoteJa"], ev["walkInNoteKo"] = wst, wja, wko
                            filled += 1
                print("IDOL_WALKIN price_notes=%d" % filled)
            except Exception as exc:  # noqa: BLE001
                print("IDOL_WALKIN error %s" % type(exc).__name__)

        # 소스별 보강(TicketDive 캐시의 walkIn="unknown" 등)이 공식 확인값 패치를 되돌리므로
        # 보강·가격 메모 fallback 뒤에 패치를 한 번 더 덮어쓴다(재수집마다 같은 값 유지).
        patched_again = apply_event_patches(events)
        if patched_again:
            print("IDOL_EVENT_PATCH re-applied=%d" % patched_again)

        # ⏰ 빈 시각 자동 보충 훅 (0크레딧) — 공식 티켓·캘린더 페이지 HTML/JSON-LD 안전 파서.
        #    수동 확인값(EVENT_FIELD_PATCHES)이 우선이고, 아직 시각이 빈 D-0~D-3 공연만 공식 페이지에서
        #    읽은 OPEN/START 를 채운다(data/time_autofill.json). 실패해도 메인 동기화는 계속.
        try:
            import oshiste_time_autofill as _time_autofill
            _tf_applied = 0
            if not dry and os.environ.get("IDOL_TIME_AUTOFILL", "1").strip() != "0":
                _tf = _time_autofill.refresh(
                    events, today.isoformat(), os.path.join(BASE, "data"),
                    sleep=float(os.environ.get("IDOL_TIME_AUTOFILL_SLEEP", "1") or 1),
                    force=os.environ.get("IDOL_TIME_AUTOFILL_FORCE", "") == "1")
                _tf_applied = _tf.get("applied", 0)
                if _tf.get("found") or _tf_applied:
                    print("IDOL_TIME_AUTOFILL found=%d applied=%d entries=%d" % (
                        len(_tf.get("found") or []), _tf_applied, _tf.get("entries", 0)))
            else:
                # IDOL_TIME_AUTOFILL=0 — 네트워크 갱신 없이 이미 저장된 보충값(data/time_autofill.json)만 적용.
                _tf_applied = _time_autofill.apply_time_autofill(events, data_dir=os.path.join(BASE, "data"))
                if _tf_applied:
                    print("IDOL_TIME_AUTOFILL applied=%d (stored)" % _tf_applied)
        except Exception as exc:  # noqa: BLE001 - 자동 보충 실패가 메인 동기화를 막지 않는다
            print("IDOL_TIME_AUTOFILL error %s" % type(exc).__name__)

        # 2026-12-27 세나님 지시(#107877) — 캐시·스냅샷에 남은 옛 '자동 수집' tour 문구도 출처 표기로 바꿔 준다.
        normalized_tours = normalize_collector_tours(events)
        if normalized_tours:
            print("IDOL_TOUR_NORM normalized=%d" % normalized_tours)

        # T-362 — 캐시의 옛 KO 라벨(좌석 등급 소실·ADV/DOOR)도 JA 원문에서 다시 만든다.
        print("IDOL_KO_REFRESH changed=%d" % refresh_event_ko_fields(events))

        # Airbnb 숙소 검색어 정규화 — 오사카 난바 연계는 그대로, 오사카 밖 원정은 그 공연 도시·회장 권역으로.
        for ev in events:
            ev["searchQuery"] = airbnb_search_query(ev)

        # 🚫 비아이돌 밴드 제외 규칙 — 어느 소스(수동·라이브하우스·포털·제보·한국·확정 대형)에서 왔든
        #    제목·출연진에 밴드 이름이 있으면 팀 DB·빈방·플래너 등 공개 산출물에서 뺀다.
        events, dropped_non_idol_band = drop_non_idol_band_events(events)
        if dropped_non_idol_band:
            print("IDOL_NON_IDOL_BAND dropped=%d total=%d" % (dropped_non_idol_band, len(events)))
        events, dropped_owarai_venue = drop_owarai_only_venue_events(events)
        if dropped_owarai_venue:
            print("IDOL_OWARAI_VENUE dropped=%d total=%d" % (dropped_owarai_venue, len(events)))
        events, dropped_non_idol_venue = drop_non_idol_venue_events(events)
        if dropped_non_idol_venue:
            print("IDOL_NON_IDOL_VENUE dropped=%d total=%d" % (dropped_non_idol_venue, len(events)))
        events, dropped_manual_ids = drop_duplicate_events(events)
        events, dropped_alias_dup2 = dedupe_alias_duplicate_events(events)
        dropped_manual_ids += len(dropped_alias_dup2)
        if dropped_manual_ids:
            print("IDOL_DUP_EVENTS dropped=%d total=%d" % (dropped_manual_ids, len(events)))
        events, dropped_non_admission2 = drop_non_admission_events(events)
        if dropped_non_admission2:
            print("IDOL_NON_ADMISSION dropped=%d total=%d" % (dropped_non_admission2, len(events)))

        # 🧹 출연진(lineup)의 추가출연자 안내문(andmore/and more!!/…)은 카드 '출연' 칩에서도 뺀다 — 팀 DB 이름과 같은 규칙.
        cleaned_lineups = 0
        for ev in events:
            lu = ev.get("lineup")
            if isinstance(lu, list) and lu:
                new_lu = [c for c in (_clean_andmore_name(x) for x in lu) if c]
                if new_lu != lu:
                    ev["lineup"] = new_lu
                    cleaned_lineups += 1
                luja = ev.get("lineupJa")
                if isinstance(luja, list) and len(luja) == len(lu):
                    ev["lineupJa"] = [c for c in (_clean_andmore_name(x) for x in luja) if c]
        if cleaned_lineups:
            print("IDOL_LINEUP_ANDMORE cleaned=%d" % cleaned_lineups)

        # 🧹 출연진(lineup)에 섞인 안내문 플레이스홀더('詳細画像をご確認下さい。'·'後日発表' 등)도 카드 '출연' 칩에서 뺀다.
        #   수동·자동 스냅샷·포털 어느 소스에서 왔든 여기서 한 번 더 걸러, 팀 DB 추출 전에 lineup 이 깨끗해진다.
        cleaned_placeholders = 0
        for ev in events:
            if strip_placeholder_lineup(ev):
                cleaned_placeholders += 1
        if cleaned_placeholders:
            print("IDOL_LINEUP_PLACEHOLDER cleaned=%d" % cleaned_placeholders)

        # 🧹 '/' 에서 갈라진 출연진 조각을 원문 표기로 되돌린다(2026-12-30 라운드15).
        #   ug → ug/y(기존 ug/y 팀으로 병합) · Jewel → B/Jewel · MERRY BAD END(メリーバッドエンド) → ふたりはメリーバッドエンド.
        #   카드 '출연' 칩의 표시 문구(data-ko/data-ja)와 data-team 이 같은 원문 표기를 쓰게 된다.
        lineup_name_fixed = 0
        for ev in events:
            for _key in ("lineup", "lineupJa"):
                _lu = ev.get(_key)
                if isinstance(_lu, list) and _lu:
                    _new = [TEAM_NAME_NOTE_FIXES.get(str(x).strip(), x) for x in _lu]
                    if _new != _lu:
                        ev[_key] = _new
                        lineup_name_fixed += 1
        if lineup_name_fixed:
            print("IDOL_LINEUP_NAME_FIX fixed=%d" % lineup_name_fixed)
        lineup_dup_split = sum(apply_lineup_event_name_fixes(ev) for ev in events)
        if lineup_dup_split:
            print("IDOL_LINEUP_DUP_SPLIT fixed=%d" % lineup_dup_split)

        # 팀 속성(성별·구분·장르·target_type) → data/idol_teams.json + 카드 data-* 속성
        # 직전 팀 DB(data/idol_teams.json) — 정본 팀 keep-list 캐리오버에 쓴다(이벤트 롤오버로 정본 팀이 사라지지 않게).
        try:
            _prev_teams_doc = load_json(TEAMS_PATH)
            prev_teams = _prev_teams_doc.get("teams") if isinstance(_prev_teams_doc, dict) else None
        except Exception:  # noqa: BLE001 - 직전 팀 DB 가 없어도 이벤트만으로 만든다
            prev_teams = None
        teams_doc, teams_index = build_teams_doc(events, load_team_profiles(), now, prev_teams=prev_teams)
        # 🆔 idol_teams 모든 행에 teamId 복사(가산 필드 · 2027-01-02 Phase 1). 이번 동기화에서 새로 생긴 키는
        #    레지스트리에 먼저 등록한다(새 키 = 해시 발급 · 결정적). 기존 teamKey 필드는 그대로.
        if not dry:
            try:
                _tis = build_team_ids.stamp_teams_doc(teams_doc, BASE, now)
                print("TEAM_IDS_TEAMS stamped=%d added=%d missing=%d count=%d" % (
                    _tis["stamped"], _tis["added"], _tis["missing"], _tis["count"]))
            except Exception as exc:  # noqa: BLE001 — teamId 복사 실패가 메인 동기화를 막지 않는다
                print("TEAM_IDS_TEAMS error %s" % type(exc).__name__)
        for ev in events:
            ev["teamAttrs"] = event_team_attrs(ev, teams_index)

        # 🎸 2027-01-01 IMG_5611·5612 긴급 수리 — 출연진 전원이 비아이돌 아티스트인 공연(HIROMI 등)이
        #   地下アイドル 탭(data-cat="chika")에 섞이던 버그. teamAttrs 기준으로 cat 을 'artist' 로 맞춘다.
        #   합동 공연(地下アイドル + artist)은 'idol' 이 targets 에 남아 chika 를 유지한다.
        _artist_cat_fixed = apply_artist_cat(events)
        if _artist_cat_fixed:
            print("IDOL_ARTIST_CAT fixed=%d" % _artist_cat_fixed)

        # 🛡 2027-01-01 P0 — 초등학생/키즈 보호 3팀(hold) 이름을 공연 화면·검색·번역 사전에서 뺀다.
        #   팀 DB(build_teams_doc)가 빈 hold 행을 만든 뒤에 불러서 팀 DB·missing_profiles 의 hold 표시는 그대로.
        events, dropped_kids_names = drop_protected_kids_names(events)
        if dropped_kids_names:
            print("IDOL_PROTECTED_KIDS_NAMES cleaned=%d total=%d" % (dropped_kids_names, len(events)))

        # 🧹 종료된 공연은 **실제 종료 시각**(JST, oshiste_event_end.ended_by_now)이 지난 만큼 공개 산출물에서 자동 제외한다.
        #   날짜가 아니라 종료 시각 기준 — 자정 넘김·새벽 종료 공연은 끝나기 전까지 남고, 종료 시각이 지나면 즉시 빠진다.
        #   (정적 HTML 을 다시 만들지 않은 사이에도 클라이언트 refreshCountdown 이 같은 규칙으로 숨긴다.)
        #   원본 큐레이션(data/idol_events.json)·자동 수집 스냅샷은 건드리지 않는다.
        events, dropped_ended = drop_ended_events(events, today, now=now)
        # 목록 카드·플래너 색인·빈방 JSON 순서: 지하 아이돌(chika) 먼저 → 나머지, 각각 start 오름차순.
        events = sort_events_for_list(events)
        print("IDOL_DROP_ENDED dropped_ended=%d total=%d" % (dropped_ended, len(events)))
        # 🛍️ 공연별 물판·체키 가격 요약(공식 페이지 본문에서 뽑은 값만) — 공개 JSON + 카드 상세 팝업.
        goods_doc, goods_text = goods_prices.build_goods_doc(events, now)
        print("IDOL_GOODS prices_events=%d items=%d" % (
            goods_doc["count"], sum(len(v["items"]) for v in goods_doc["events"].values())))
        teams_text = json.dumps(teams_doc, ensure_ascii=False, indent=1) + "\n"
        # 웹 파생 사본(원본은 그대로) — team-card.js 모달용 필드만 / oshi-board.js 용 name·nameKo·photo 만.
        teams_web_text = idol_teams_web.dump_teams_web(teams_doc)
        teams_index_text = idol_teams_web.dump_teams_index(teams_doc)
        team_alias_text = idol_teams_web.dump_team_alias_index(teams_doc)
        print("IDOL_TEAMS_WEB teams=%d bytes=%d index_bytes=%d alias_bytes=%d" % (
            len(teams_doc["teams"]), len(teams_web_text), len(teams_index_text), len(team_alias_text)))
        tc = teams_doc["counts"]
        print("IDOL_TEAMS teams=%d gender=%s category=%s genres=%s target=%s" % (
            tc["teams"], tc["gender"], tc["category"], tc["genres"], tc["target_type"]))

        preserve_availability = os.environ.get("IDOL_PRESERVE_AVAILABILITY", "").strip() == "1"
        avail = {}
        if preserve_availability:
            # 라이브 빈방 재계산을 건너뛰고 직전 공개 JSON(예: ics 기반)을 보존한다.
            # GOOGLE_SA_JSON 없는 수동 배포(publish_idol.sh)에서 csv 로 강등되지 않게.
            try:
                prev_doc = load_json(OUT_JSON)
            except Exception:
                prev_doc = {}
            source = prev_doc.get("source") or "ics"
            window = prev_doc.get("sourceWindow") or {"from": None, "to": None}
            availability = build_availability_preserved(events, rooms, today, prev_doc)
            print("IDOL_AVAIL preserve=1 source=%s window=%s~%s" % (
                source, window.get("from"), window.get("to")))
        else:
            source = choose_source(os.environ.get("IDOL_SOURCE", "auto"))

            stays = [resolve_stay(ev, today)[:2] for ev in events]
            lo = min(ci for ci, _ in stays)
            hi = max(co for _, co in stays) - datetime.timedelta(days=1)

            if source == "ics":
                avail = load_blocked_ics(rooms, lo, hi)
                window = {"from": lo.isoformat(), "to": hi.isoformat()}
            else:
                codes = load_sheet_codes(cfg)
                avail = {"codes": codes}
                days = sorted({d for table in codes.values() for d in table})
                window = {"from": days[0] if days else None, "to": days[-1] if days else None}

            availability = build_availability(events, rooms, source, avail, today)
        summary = summarize(events, availability)
        summary["auto"] = sum(1 for e in events if e.get("auto"))
        summary["portal"] = len(portal_events)
        summary["user"] = sum(1 for e in events if e.get("user"))
        summary["korea"] = sum(1 for e in events if _is_korea_event(e))
        summary["korea_auto"] = sum(1 for e in events if e.get("koreaAuto"))
        doc = {
            "schema": 1,
            "generatedAt": now.isoformat(timespec="seconds"),
            "today": today.isoformat(),
            "inputHash": cur_hash,
            "source": source,
            "sourceWindow": window,
            "summary": summary,
            "rooms": [public_room(r) for r in rooms],
            "events": availability,
        }
        json_text = json.dumps(doc, ensure_ascii=False, indent=1) + "\n"
        planner_doc = build_planner_doc(events, now)
        planner_text = json.dumps(planner_doc, ensure_ascii=False,
                                  separators=(",", ":")) + "\n"
        # 🪶 planner 웹 사본(2027-01-02 Phase 3) — planner.js 가 읽는 22필드만(원본 불변). −1.26MB raw / −180KB gz.
        planner_web_text = idol_teams_web.dump_planner_web(planner_doc)
        # 🪶 멤버 랭킹 웹 사본 2종(Phase 3) — ranking.js·team-card.js 가 읽는 필드만(원본 불변).
        member_web_texts = idol_member_web.dump_all(BASE)
        top_doc = build_top10_doc(planner_doc["events"], today, now=now,
                                  exclude_keys=promo_excluded_team_keys(teams_doc))
        top_text = json.dumps(top_doc, ensure_ascii=False, separators=(",", ":")) + "\n"
        # 🎉 기념일(anniversary.html) 카드별 '팀 공연 보기' 링크 판정 — 다음 공연 목록(planner_doc)에 실제로
        #    출연하는 기념일 팀만 data/anniversary_team_perf.json 에 담는다(없는 팀에는 링크를 걸지 않는다).
        anniv_perf_text = None
        try:
            import oshiste_anniversary_perf as _anniv_perf
            anniv_perf_text = _anniv_perf.build_text(planner_doc["events"], now, BASE)
        except Exception as exc:  # noqa: BLE001 - 링크 판정 실패가 메인 동기화를 막지 않는다
            print("ANNIVERSARY_PERF error %s" % type(exc).__name__)
        # JSON-LD 구조화 데이터: idol-stay 대표 대형 공연은 top10(실제 데이터)에서 가져온다.
        # ① 경량화 — 첫 화면 카드만 HTML 인라인, 나머지는 청크 JSON(chunk_docs)으로 나는다.
        html_text, chunk_docs = render_page_payload(template, events, availability, today, updated,
                                                    jsonld_events=top_doc.get("events") or events, now=now)
        try:
            venue_guides_doc = load_json(VENUE_GUIDES_PATH)
        except Exception:  # noqa: BLE001 - 가이드 JSON 이 없어도 페이지 생성은 계속
            venue_guides_doc = None
        static_updates = update_static_jsonld(top_doc, venue_guides_doc)
        static_updates += update_ads_stats(
            visible_event_count(events, now), tc["teams"],
            sum(1 for t in teams_doc["teams"] if t.get("photo") or t.get("bio") or t.get("bioJa")), today)
        # SEO 키워드 랜딩(장르 → 지역 → 오늘/주말) — 오사카 공개 일정으로 매 동기화마다 다시 렌더한다.
        try:
            landing_docs = oshiste_landing.build_all(
                planner_doc["events"], today, now, venue_guides_doc, guide_slug=venue_guide_slug)
            # 일본어 전용 진입 페이지(오늘 랜딩의 일본어 OG 카드·즉시 이동) — 오늘 페이지가 있을 때만
            ja_entry = oshiste_landing.build_ja_entry(planner_doc["events"], today)
            if ja_entry:
                landing_docs[oshiste_landing.JA_ENTRY_FILE] = ja_entry
            # 일본어 전용 OGP 진입 URL 4장 — idol-stay-ja · rookies-ja · venues-ja · index-ja
            for ja_name, ja_text in oshiste_landing.build_ja_entries(planner_doc["events"], today).items():
                landing_docs[ja_name] = ja_text
            # ads.html 일본어 진입 셸(ads-ja.html) — 404 였던 URL 에 200 셀 추가(2027-01-01 P1).
            landing_docs[oshiste_landing.ADS_JA_FILE] = oshiste_landing.build_ads_ja_entry()
        except Exception as exc:  # noqa: BLE001 - 랜딩 실패가 메인 페이지 갱신을 막지 않는다
            print("IDOL_LANDING error %s" % type(exc).__name__)
            landing_docs = {}

        # 🌟 이달의 신인(rookies.html + data/idol_rookies.json) — 이번 달·다음 달 데뷔·신멤버·재시동 공연.
        #   제목 근거만으로 분류하고, 팀 사진·소개·대표 영상은 검증된 프로필이 있을 때만 붙인다.
        rookies_docs = {}
        try:
            try:
                videos_doc = load_json(os.path.join(BASE, "data", "team_videos.json"))
            except Exception:  # noqa: BLE001 - 영상 JSON 이 없어도 신인 페이지는 만든다
                videos_doc = None
            rookies_docs = oshiste_rookies.build_all(
                planner_doc["events"], today, now, teams_doc, videos_doc, base_dir=BASE)
            rdoc = json.loads(rookies_docs["data/idol_rookies.json"])
            print("IDOL_ROOKIES total=%d debut=%d member_restart=%d months=%s" % (
                rdoc["counts"]["total"], rdoc["counts"]["debut"], rdoc["counts"]["member_restart"],
                ",".join(rdoc["window"]["months"])))
        except Exception as exc:  # noqa: BLE001 - 신인 페이지 실패가 메인 페이지 갱신을 막지 않는다
            print("IDOL_ROOKIES error %s" % type(exc).__name__)
            rookies_docs = {}

        # 🆓 무료 라이브(free-live.html + data/idol_free_lives.json + free-live-ja.html 스텁)
        #   제목·요금 문구 근거로 complete(일반 무료) / conditional(조건부 ¥0) 분류, 오탐(초·중학생 무료 등) 제외.
        free_live_docs = {}
        try:
            free_live_docs = oshiste_free_live.build_all(
                planner_doc["events"], curated, auto_events, free_live_portal_raw, today, now, base_dir=BASE)
            fdoc = json.loads(free_live_docs["data/idol_free_lives.json"])
            fc = fdoc["counts"]
            print("IDOL_FREE_LIVE total=%d complete=%d conditional=%d excluded=%d regions=%s" % (
                fc["total"], fc["complete"], fc["conditional"], fc["excluded"],
                ",".join("%s:%d" % (k, v) for k, v in sorted(fc["byRegion"].items()))))
        except Exception as exc:  # noqa: BLE001 - 무료 라이브 실패가 메인 페이지 갱신을 막지 않는다
            print("IDOL_FREE_LIVE error %s" % type(exc).__name__)
            free_live_docs = {}

        auto_doc_text = None
        if auto_report.get("status") == "ok":
            # 2026-12-30 라운드12 — 자동 수집 스냅샷에도 안내문·정크 출연진(플레이스홀더·정크 12건)이 남지 않게 저장 전에 거른다.
            # (merge 뒤 공개 산출물 정리와 같은 규칙 — 라이브하우스 월간 페이지 파싱 lineup 은 이 정리를 거치지 않는다.)
            for _e in auto_events:
                strip_placeholder_lineup(_e)
                # 2026-12-31 — 출연 형태 접두어('オープニングアクト：BLUE DAYS CLUB' → 'BLUE DAYS CLUB')도 스냅샷에 남기지 않는다.
                for _k in ("lineup", "lineupJa"):
                    _lu = _e.get(_k)
                    if isinstance(_lu, list) and _lu:
                        _new = [TEAM_NAME_NOTE_FIXES.get(str(x).strip(), x) for x in _lu]
                        if _new != _lu:
                            _e[_k] = _new
            last = max([datetime.date.fromisoformat(e["end"]) for e in curated] + [today])
            mm = month_list(today, last)
            auto_doc = {
                "schema": 1,
                "generatedAt": now.isoformat(timespec="seconds"),
                "source": "osaka & tokyo livehouse official calendars (osaka: clubdrop.jp, beyond-osaka.jp, osaka-varon.jp, osaka-zeela.jp, vijon.jp, bangboo.jp / tokyo: zirco-tokyo.jp, deseo.co.jp, creato.bz, selene.studio, re-voice.tokyo)",
                "venues": [{"key": v["key"], "name": v["name"], "region": v.get("region", "osaka"),
                            "calendar": v["calendar_url"]} for v in LIVEHOUSES],
                "window": {"from": "%04d-%02d" % mm[0], "to": "%04d-%02d" % mm[-1]},
                "report": {k: auto_report.get(k) for k in ("months", "pages_ok", "pages_failed", "pages_missing", "entries",
                                                           "kept", "dropped_past", "dropped_curated",
                                                           "dropped_same", "dropped_non_idol_band", "detail_cached",
                                                           "detail_fetched", "detail_failed", "keyword_filtered",
                                                           "skipped", "errors")},
                "events": auto_events,
            }
            auto_doc_text = json.dumps(auto_doc, ensure_ascii=False, indent=1) + "\n"

        checks = [("data/idol_availability.json", json_text), ("idol-stay.html", html_text),
                  ("data/idol_planner_events.json", planner_text),
                  ("data/idol_planner_events_web.json", planner_web_text),
                  ("data/oshiste_top10.json", top_text)]
        # ⚠️ 멤버 랭킹 웹 사본 2종(idol_member_sns_web · idol_member_followers_web)은 이 안전 가드(호실 번호 패턴)에
        #    넣지 않는다 — 본문 숫자(팔로워·순위)가 702·705·802·803·805 와 우연히 같아 오탐이 난다(2027-01-02 실측).
        #    두 사본은 주소·방 정보가 없는 랭킹 숫자·핸들·SNS URL 뿐이다.
        if anniv_perf_text is not None:
            checks.append(("data/anniversary_team_perf.json", anniv_perf_text))
        for chunk_name, chunk_text in chunk_docs.items():
            checks.append((chunk_name, chunk_text))
        if auto_doc_text is not None:
            checks.append(("data/idol_events_auto.json", auto_doc_text))
        if portal_text is not None:
            checks.append(("data/idol_portal_events.json", portal_text))
        if td_cache_text is not None:
            checks.append(("data/idol_ticketdive_cache.json", td_cache_text))
        if tiget_cache_text is not None:
            checks.append(("data/idol_tiget_cache.json", tiget_cache_text))
        if lp_enrich_text is not None:
            checks.append(("data/idol_livepocket_cache.json", lp_enrich_text))
        if korea_auto_text is not None:
            checks.append(("data/idol_korea_auto.json", korea_auto_text))
        checks.append(("data/event_goods_prices.json", goods_text))
        checks.append(("data/idol_teams.json", teams_text))
        checks.append(("data/idol_teams_web.json", teams_web_text))
        checks.append(("data/idol_teams_index.json", teams_index_text))
        checks.append(("data/team_alias_index.json", team_alias_text))
        for path, text in static_updates:
            checks.append((os.path.basename(path), text))
        for name, text in landing_docs.items():
            checks.append((name, text))
        for name, text in rookies_docs.items():
            checks.append((name, text))
        for name, text in free_live_docs.items():
            checks.append((name, text))
        for name, text in checks:
            bad = public_safety_violations(text)
            if bad:
                raise SourceError("public safety guard tripped in %s: %s" % (name, ",".join(bad)))

        print("IDOL_STAY source=%s window=%s~%s events=%d(auto %d) open=%d full=%d unknown=%d ended=%d na=%d korea=%d" % (
            source, window.get("from"), window.get("to"), summary["events"], summary["auto"], summary["open"],
            summary["full"], summary["unknown"], summary["ended"], summary["na"], summary.get("korea", 0)))
        for a in availability:
            if a["status"] == "open":
                print("  OPEN %s %s~%s %d실 %s" % (
                    a["id"], a["stay"]["checkin"], a["stay"]["checkout"], a["freeCount"],
                    ", ".join(r["short"] for r in a["freeRooms"])))
        if source == "ics" and avail.get("empties"):
            print("  empty calendars (confirmed twice): %d" % len(avail["empties"]))

        if dry:
            print("DRY_RUN: files not written")
            return 0

        try:
            wrote = []
            if auto_doc_text is not None:
                wrote.append(write_if_changed(AUTO_EVENTS_PATH, auto_doc_text))
            if portal_text is not None:
                wrote.append(write_if_changed(PORTAL_PATH, portal_text))
            if td_cache_text is not None:
                wrote.append(write_if_changed(td_cache_path, td_cache_text))
            if tiget_cache_text is not None:
                wrote.append(write_if_changed(tiget_cache_path, tiget_cache_text))
            if lp_enrich_text is not None:
                wrote.append(write_if_changed(lp_cache_path, lp_enrich_text))
            if korea_auto_text is not None:
                wrote.append(write_if_changed(KOREA_AUTO_PATH, korea_auto_text))
            wrote.append(write_if_changed(GOODS_PRICES_PATH, goods_text))
            wrote.append(write_if_changed(TEAMS_PATH, teams_text))
            wrote.append(write_if_changed(TEAMS_WEB_PATH, teams_web_text))
            wrote.append(write_if_changed(TEAMS_INDEX_PATH, teams_index_text))
            wrote.append(write_if_changed(TEAM_ALIAS_INDEX_PATH, team_alias_text))
            wrote.append(write_if_changed(OUT_JSON, json_text))
            wrote.append(write_if_changed(OUT_PLANNER_JSON, planner_text))
            wrote.append(write_if_changed(OUT_PLANNER_WEB_JSON, planner_web_text))
            for _mw_name, _mw_text in member_web_texts.items():
                wrote.append(write_if_changed(os.path.join(BASE, "data", _mw_name), _mw_text))
            wrote.append(write_if_changed(OUT_TOP10_JSON, top_text))
            if anniv_perf_text is not None:
                wrote.append(write_if_changed(os.path.join(BASE, "data", "anniversary_team_perf.json"), anniv_perf_text))
            wrote_html = write_if_changed(OUT_HTML, html_text)
            wrote.append(wrote_html)
            changed_pages = ["idol-stay.html"] if wrote_html else []
            # 지연 로딩 카드 청크 — 이번에 안 쓰인 옜 청크는 지운다.
            for chunk_name, chunk_text in chunk_docs.items():
                wrote.append(write_if_changed(os.path.join(BASE, chunk_name), chunk_text))
            wrote.append(remove_stale_card_chunks(chunk_docs) > 0)
            for path, text in static_updates:
                flag = write_if_changed(path, text)
                wrote.append(flag)
                if flag:
                    changed_pages.append(os.path.basename(path))
            for name, text in landing_docs.items():
                flag = write_if_changed(os.path.join(BASE, name), text)
                wrote.append(flag)
                if flag:
                    changed_pages.append(name)
            for name, text in rookies_docs.items():
                flag = write_if_changed(os.path.join(BASE, name), text)
                wrote.append(flag)
                if flag:
                    changed_pages.append(name)
            for name, text in free_live_docs.items():
                flag = write_if_changed(os.path.join(BASE, name), text)
                wrote.append(flag)
                if flag:
                    changed_pages.append(name)
            wrote.append(oshiste_sitemap.sync_sitemap(today, changed_pages))
            # 📤 SNS 대상 목록(0크레딧) — 프로필이 바뀌었으면 data/targets/* (미유 IG · 아이미 YT · TikTok 대상
            #    CSV + summary.json) 도 함께 갱신한다. 전용 export-sns-targets 워크플로가 돌기 전에도 기존 Sheet Sync 가 이어받는다.
            try:
                import export_sns_targets as _sns_targets
                with open(os.path.join(BASE, "data", "idol_team_profiles.json"), "rb") as _pf:
                    _sns_files, _ = _sns_targets.generate(_pf.read())
                _sns_changed = _sns_targets.write_outputs(os.path.join(BASE, "data", "targets"), _sns_files)
                print("SNS_TARGETS %s" % (("changed=" + ",".join(_sns_changed)) if _sns_changed else "same"))
            except Exception as exc:  # noqa: BLE001 — 대상 목록 갱신 실패가 메인 동기화를 막지 않는다
                print("SNS_TARGETS error %s" % type(exc).__name__)
            # 🕳 빈 프로필 팀 우선순위 큐(0크레딧) — 프로필·팀이 바뀌었으면 data/targets/missing_profiles.{csv,json}
            #    도 함께 갱신한다(신규 빈 팀 isNew · GITHUB_STEP_SUMMARY 상위 10팀). 워크플로 파일 권한 제한으로
            #    export_sns_targets 와 같은 방식 — Sheet Sync(Sync idol-stay 스텝) 안에서 이어받는다.
            try:
                import export_missing_profiles as _missing_profiles
                _mp_rc = _missing_profiles.main([
                    "--teams", os.path.join(BASE, "data", "idol_teams.json"),
                    "--profiles", os.path.join(BASE, "data", "idol_team_profiles.json"),
                    "--out-dir", os.path.join(BASE, "data", "targets"),
                    "--today", today.isoformat(),
                ])
                print("MISSING_PROFILES rc=%d" % _mp_rc)
            except Exception as exc:  # noqa: BLE001 — 큐 갱신 실패가 메인 동기화를 막지 않는다
                print("MISSING_PROFILES error %s" % type(exc).__name__)
            # ⏰ 당일~D-3 공연 시간 미확정·휴업/휴관 안내문 가드(0크레딧) — data/targets/missing_times_near.json
            #    2027-01-01 세나님 지시("이런건 서비스 자체 신뢰도야" · "재발방지 해줘") — 공개 색인에서 자동 탐지해 기록한다.
            try:
                import export_missing_times_near as _missing_times
                _mt = _missing_times.run(os.path.join(BASE, "data"), today.isoformat())
                _mtc = _mt["counts"]
                print("MISSING_TIMES_NEAR missing=%d today=%d notice=%d" % (
                    _mtc["missingTimes"], _mtc["missingTimesToday"], _mtc["noticePattern"]))
            except Exception as exc:  # noqa: BLE001 — 가드 리포트 실패가 메인 동기화를 막지 않는다
                print("MISSING_TIMES_NEAR error %s" % type(exc).__name__)
            # 📈 YouTube·TikTok 실측 자동 갱신분을 SNS 합계에 반영(크레딧 0) — 6시간 sync-team-profiles 가
            #    `data/team_profiles_state/sns_measure/cache.json` 에 새로 잰 값을 쌓으면, `data/sns_sources/`
            #    스냅샷에 덧씌워 `data/idol_sns_totals.json` · `data/sns_totals_report.json` 을 다시 만든다.
            #    이미 실측값이 있는 팀의 숫자만 갱신하고 유효 팀 수(counts)가 달라지면 스스로 중단한다.
            try:
                import oshiste_sns_measure as _sns_measure
                _sm = _sns_measure.rebuild_totals(BASE)
                print("SNS_MEASURE_REBUILD changed=%s applied=%s skipped=%s" % (
                    _sm.get("changed"), json.dumps(_sm.get("applied") or {}), _sm.get("skipped")))
            except Exception as exc:  # noqa: BLE001 — 리빌드 실패가 메인 동기화를 막지 않는다
                print("SNS_MEASURE_REBUILD error %s" % type(exc).__name__)
            # 🛡 솔로 SNS 누락 감지 가드(0크레딧) — X 랭킹에 없는 솔로가 실측 ok 인데도 SNS 합계에서 빠졌는지,
            #    아직 실측 대상인 솔로가 몇 팀인지 data/targets/missing_solo_sns.{json,csv} 로 남기고 ::warning 출력.
            try:
                import export_missing_solo_sns as _missing_solo
                _ms = _missing_solo.run(BASE)
                _msc = _ms["counts"]
                print("MISSING_SOLO_SNS needs=%d guarded=%d noLinks=%d recovered=%d alarms=%d changed=%s" % (
                    _msc["needsMeasurement"], _msc["guarded"], _msc["noLinks"], _msc["recovered"],
                    _msc["alarms"], ",".join(_ms.get("_changed") or []) or "same"))
            except Exception as exc:  # noqa: BLE001 — 가드 리포트 실패가 메인 동기화를 막지 않는다
                print("MISSING_SOLO_SNS error %s" % type(exc).__name__)
            # 🏷 SNS 합계 누락 감지(0크레딧 · 2027-01-02 세나님 승인) — 팀 프로필에 공식 X/IG/TT 링크가 있는데
            #    idol_sns_totals.json 에 없는 팀(+별칭 매핑·별칭 중복 후보)을 data/targets/missing_sns_totals.json 으로 남긴다.
            try:
                import export_missing_sns_totals as _missing_sns_totals
                _msnt = _missing_sns_totals.run(BASE)
                _msntc = _msnt["counts"]
                print("MISSING_SNS_TOTALS missing=%d guarded=%d aliasMapped=%d aliasDup=%d changed=%s" % (
                    _msntc["missing"], _msntc["guarded"], _msntc["aliasMapped"],
                    _msntc["aliasDuplicateCandidates"], ",".join(_msnt.get("_changed") or []) or "same"))
            except Exception as exc:  # noqa: BLE001 — 감지 리포트 실패가 메인 동기화를 막지 않는다
                print("MISSING_SNS_TOTALS error %s" % type(exc).__name__)
            # 🧭 6칸 SNS 상태 스냅샷(0크레딧) — 팀/멤버 × 지역 × 플랫폼별 실측·비공개·정지·계정없음·미확인·대상아님.
            #    MINT Office 🎤 오시스테 탭의 6칸 누적 막대가 oshiste.com/data/targets/sns_status_summary.json 을 읽는다.
            #    분류 배치(data/sns_status/*.json)와 공개 실측 수치가 바뀌면 자동으로 다시 만든다.
            try:
                import build_sns_status_summary as _sns_status
                _ss = _sns_status.run(BASE)
                print("SNS_STATUS_SUMMARY changed=%s batches=%d issues=%d" % (
                    _ss.get("changed"), _ss.get("batches") or 0, _ss.get("issues") or 0))
            except Exception as exc:  # noqa: BLE001 — 6칸 스냅샷 실패가 메인 동기화를 막지 않는다
                print("SNS_STATUS_SUMMARY error %s" % type(exc).__name__)
            # 🖼 이벤트 포스터 증분 자동 수집(0크레딧) — 2027-01-02 세나님 "포스터는 계속 넣어줘".
            #    이번 동기화의 플래너 이벤트 중 아직 포스터를 못 채운 "신규 공연"만 증분 수집기로 이어서 채운다
            #    (기존 ok·쿨다운은 needs_check 가 건너뛰어 새 페이지 요청만 발생). 실행당 max_fetch 12건 · 40초 예산,
            #    외부 티켓사 오류는 collect_for_sync 안에서 삼켜 상태만 돌려주므로 여기서도 한 번 더 try/except 로 막는다.
            #    `OSHISTE_SKIP_POSTER_COLLECT=1` 이면 요청·파일 변경 없이 건너뛴다(단위 테스트·긴급 정지).
            try:
                import collect_event_posters as _posters
                _pc = _posters.collect_for_sync(BASE, planner_doc["events"], now=now)
                _pcs = _pc.get("stats") or {}
                if _pc.get("status") in ("ok", "noop"):
                    print("POSTER_COLLECT status=%s pending=%d fetched=%d ok=%d no_poster=%d failed=%d blocked=%d changed=%s sidecar=%d elapsed=%.1fs stopped=%s" % (
                        _pc.get("status"), _pc.get("pending", 0), _pcs.get("fetched", 0), _pcs.get("ok", 0),
                        _pcs.get("no_poster", 0), _pcs.get("failed", 0), _pcs.get("blocked", 0),
                        str(bool(_pc.get("changed"))).lower(), _pc.get("sidecar", 0), _pc.get("elapsed", 0.0),
                        _pcs.get("stopped") or _pc.get("reason") or "-"))
                else:
                    print("POSTER_COLLECT status=%s reason=%s changed=false" % (
                        _pc.get("status"), _pc.get("reason") or "-"))
            except Exception as exc:  # noqa: BLE001 — 포스터 수집 실패가 메인 동기화를 막지 않는다
                print("POSTER_COLLECT error %s" % type(exc).__name__)
            # 🖼 이벤트 포스터 사이드카 정리(0크레딧) — 수집 캐시(state)의 ok 중 현재 플래너에 있는 이벤트만 남긴다.
            #    공연 종료·롤오버로 플래너에서 빠진 이벤트가 사이드카에 쌈이면 stale 이 늘어 테스트 가드(≤5%)가 깨진다.
            #    posters 맵이 그대로면 파일을 다시 쓰지 않는다(generatedAt 유지 · 불필요한 커밋 0).
            try:
                import collect_event_posters as _posters
                _pp_changed = _posters.prune_sidecar(BASE, planner_doc["events"])
                print("POSTER_PRUNE changed=%s" % _pp_changed)
            except Exception as exc:  # noqa: BLE001 — 포스터 정리 실패가 메인 동기화를 막지 않는다
                print("POSTER_PRUNE error %s" % type(exc).__name__)
        except OSError as exc:
            print("FAIL write: %s" % type(exc).__name__)
            return 3
        # 🆔 teamId 불변식 CI 게이트(2027-01-02 Phase 1) — 파생 teamId ⊆ data/team_ids.json(정본 상태).
        #    위반이 있으면 이번 산출물을 커밋하지 않는다(워크플로가 실패 → push 안 함).
        try:
            _tc = check_team_ids.check(BASE)
            print("TEAM_IDS_CHECK ok=%s teams=%d records=%d violations=%d warnings=%d" % (
                str(_tc["ok"]).lower(), _tc["teams"], _tc["derived_records"], len(_tc["violations"]), len(_tc["warnings"])))
            if not _tc["ok"]:
                raise SourceError("TEAM_IDS_CHECK violations=%d %s" % (
                    len(_tc["violations"]), " | ".join(_tc["violations"][:3])))
        except SourceError:
            raise
        except Exception as exc:  # noqa: BLE001 — 검사 자체가 실패해도 원인은 로그로 남긴다
            print("TEAM_IDS_CHECK error %s" % type(exc).__name__)
        # 🔗 재발 가드(2027-01-02 Phase 2) — "실측>0 인데 memberProfiles URL 빈 칸" 이 남았는지 매 실행 출력.
        #    0 이 아니면 다음 실행의 MEMBER_SNS_URL_SYNC 가 채운다(보호·충돌·죽은 링크는 스킵이라 세지 않는다).
        try:
            import member_sns_url_sync as _member_sns_sync
            _drift = _member_sns_sync.drift_count(BASE)
            print("MEMBER_SNS_URL_DRIFT missing=%d ig=%d tt=%d skipped=%d conflicts=%d" % (
                _drift["rows"], _drift["instagram"], _drift["tiktok"], _drift["skipped"], _drift["conflicts"]))
        except Exception as exc:  # noqa: BLE001
            print("MEMBER_SNS_URL_DRIFT error %s" % type(exc).__name__)
        labels = (["auto"] if auto_doc_text is not None else []) + (["portal"] if portal_text is not None else []) \
            + (["tdcache"] if td_cache_text is not None else []) \
            + (["tigetcache"] if tiget_cache_text is not None else []) \
            + (["lpcache"] if lp_enrich_text is not None else []) \
            + (["koreaauto"] if korea_auto_text is not None else []) \
            + ["goods", "teams", "teamsweb", "teamsindex", "teamalias", "json", "planner", "plannerweb"] \
            + [os.path.splitext(_n)[0] for _n in member_web_texts] \
            + ["top", "html"] \
            + ["chunk%d" % i for i in range(len(chunk_docs))] + ["chunkclean"] \
            + [os.path.splitext(os.path.basename(p))[0] for p, _ in static_updates] \
            + [os.path.splitext(name)[0] for name in landing_docs] \
            + [os.path.splitext(os.path.basename(name))[0] for name in rookies_docs] \
            + [os.path.splitext(os.path.basename(name))[0] for name in free_live_docs] + ["sitemap"]
        print("IDOL_STAY_FILES " + " ".join("%s=%s" % (k, "changed" if w else "same") for k, w in zip(labels, wrote)))
        return 0
    except SourceError as exc:
        print("FAIL " + scrub(exc))
        return 2
    except Exception as exc:  # noqa: BLE001 - workflow log must stay one clean line
        print("FAIL unexpected " + scrub("%s: %s" % (type(exc).__name__, exc)))
        return 2


if __name__ == "__main__":
    sys.exit(main())
