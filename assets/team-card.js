/* 오시스테(推しステ) 출연진 프로필 카드 모달
 * - 공연 카드 안의 출연 칩(.act-chip.team-link[data-team]) 클릭 시 바텀시트 모달 표시
 * - data/idol_teams_web.json(웹 사본)을 클릭 시 1회 fetch 후 메모리 캐시
 * - 사진 없음/로드 실패 → 그라데이션 이니셜 아바타로 자동 폴백
 */
(function () {
  "use strict";

  // 데이터 JSON 은 고정 버전 쿼리(?v=) 없이 cache:"no-cache" 로 매번 ETag 재검증한다
  // (변경 없으면 304·0바이트, 바뀌면 즉시 최신본). 같은 URL 은 페이지 안의 다른 스크립트(ranking.js 등)와
  // 공용 캐시(window.__oshisteJsonCache)로 한 번만 받는다.
  var DATA_URL = "data/idol_teams_web.json";  // 웹 모달용 사본(idol_teams.json 에서 웹 미사용 필드 제거)
  // 대표곡 공식 MV/공식 라이브 영상(data/team_videos.json) — 모달을 열 때 1회만 lazy fetch.
  var VIDEOS_URL = "data/team_videos.json";
  // 📸 팀별 상시 체키·특전회 요금표(data/team_cheki_prices.json) — 모달을 열 때 1회만 lazy fetch.
  var CHEKI_URL = "data/team_cheki_prices.json";
  // 🔗 팀 공식 SNS 통합 목록(data/team_social.json — 시트 3탭 + 프로필 + MV 병합본).
  //    X · Instagram · YouTube · TikTok 공식 아이콘 버튼의 1차 출처다(로드 실패 시 기존 links 로 폴백).
  var SOCIAL_URL = "data/team_social.json";
  // 🏆 멤버·그룹 X 팔로워 랭킹(data/idol_member_followers.json) — 모달을 열 때 1회만 lazy fetch.
  //    팀 헤더의 🏆 순위 배지 · 멤버 칸의 팔로워·#순위 배지에 쓴다. 실패해도 카드 기본 동작은 그대로.
  //    ranking.html 에서는 ranking.js 가 먼저 받은 같은 URL 문서를 공용 캐시에서 재사용한다(중복 fetch 0).
  var FOLLOWERS_URL = "data/idol_member_followers_web.json";
  // 🏷 별칭 정규화 키 → 정본 정규화 키 (2027-01-02 배지 누락 수정) — 팀 프로필 aliases·별칭 행(aliasOf)으로
  //    연결된 카드 라벨(예: 大阪24区ガールズ～2027お正月特別編成～)도 정본 팀 랭킹 배지를 찾도록 한다.
  //    작은 파생 인덱스(무거운 idol_teams_web.json 을 추가로 받지 않는다) · 실패해도 배지 외 동작은 그대로.
  var ALIAS_URL = "data/team_alias_index.json";
  // 📊 멤버별 SNS(X·Instagram·TikTok) 팔로워 실측값(data/idol_member_sns.json) — 모달을 열 때 1회만 lazy fetch.
  //    멤버 카드의 플랫폼별 미니 배지(X 57.4万 #3 · IG 107万 #1 · TT 82.6万 #4)와 플랫폼별 순위에 쓴다.
  var MEMBER_SNS_URL = "data/idol_member_sns_web.json";
  // 🧹 죽은 SNS 링크(not_found 확정) 자동 숨김 목록(data/sns_not_found.json) — 모달을 열 때 1회만 lazy fetch.
  //    수집 결과에서 status=not_found 로 확정된 URL만 담는다(pending/private/failed·교정된 URL 은 넣지 않는다).
  //    team = 팀 공식 SNS 아이콘 버튼, member = 멤버 카드 개인 SNS 아이콘을 같은 URL 이면 숨긴다.
  var SNS_NOT_FOUND_URL = "data/sns_not_found.json";
  // 공용 JSON 문서 캐시 — 같은 URL 은 페이지 안에서 한 번만 받는다(ranking.js 와 window.__oshisteJsonCache 공유).
  // 실패한 요청은 캐시에서 지워 다음 호출이 다시 시도할 수 있게 한다.
  var JSON_DOC_CACHE = (typeof window !== "undefined")
    ? (window.__oshisteJsonCache || (window.__oshisteJsonCache = {})) : {};
  function sharedJsonDoc(url, startFetch) {
    if (JSON_DOC_CACHE[url]) return JSON_DOC_CACHE[url];
    var p = startFetch();
    JSON_DOC_CACHE[url] = p;
    p.catch(function () { if (JSON_DOC_CACHE[url] === p) delete JSON_DOC_CACHE[url]; });
    return p;
  }
  var MEMBER_SNS_PLATS = ["x", "instagram", "tiktok"];
  var MEMBER_SNS_SHORT = { x: "X", instagram: "IG", tiktok: "TT" };
  // 공식 SNS 아이콘 버튼 정의(순서 고정) — 라벨·아이콘은 공식 브랜드 표시를 쓴다.
  var SNS_DEFS = [
    { key: "x", label: "X" },
    { key: "instagram", label: "Instagram" },
    { key: "youtube", label: "YouTube" },
    { key: "tiktok", label: "TikTok" }
  ];
  var SNS_ICON_SVG = {
    x: '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="currentColor" d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"/></svg>',
    instagram: '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="2.7" y="2.7" width="18.6" height="18.6" rx="5.4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4.4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.4" cy="6.6" r="1.3" fill="currentColor"/></svg>',
    youtube: '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path fill="#FF0000" d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2 31.2 31.2 0 0 0 0 12a31.2 31.2 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1A31.2 31.2 0 0 0 24 12a31.2 31.2 0 0 0-.5-5.8z"/><path fill="#FFFFFF" d="M9.6 15.6V8.4L15.8 12z"/></svg>'
,
    tiktok: '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><g transform="translate(12 12) scale(0.86) translate(-12 -12)"><path fill="#25F4EE" transform="translate(-0.9 -0.6)" d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/><path fill="#FE2C55" transform="translate(0.9 0.6)" d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/><path fill="#FFFFFF" d="M12.525.02c1.31-.02 2.61-.01 3.91-.02.08 1.53.63 3.09 1.75 4.17 1.12 1.11 2.7 1.62 4.24 1.79v4.03c-1.44-.05-2.89-.35-4.2-.97-.57-.26-1.1-.59-1.62-.93-.01 2.92.01 5.84-.02 8.75-.08 1.4-.54 2.79-1.35 3.94-1.31 1.92-3.58 3.17-5.91 3.21-1.43.08-2.86-.31-4.08-1.03-2.02-1.19-3.44-3.37-3.65-5.71-.02-.5-.03-1-.01-1.49.18-1.9 1.12-3.72 2.58-4.96 1.66-1.44 3.98-2.13 6.15-1.72.02 1.48-.04 2.96-.04 4.44-.99-.32-2.15-.23-3.02.37-.63.41-1.11 1.04-1.36 1.75-.21.51-.15 1.07-.14 1.61.24 1.64 1.82 3.02 3.5 2.87 1.12-.01 2.19-.66 2.77-1.61.19-.33.4-.67.41-1.06.1-1.79.06-3.57.07-5.36.01-4.03-.01-8.05.02-12.07z"/></g></svg>'
  };
  // 🎵 멤버 카드용 TikTok 아이콘 — 흰 바탕에서 흰 음표 몸통(#FFFFFF)이 사라져 흐려 보이던 문제(2026-12-31 지시)로
  //    음표 몸통을 진한 검정(#111111)으로 바꾸고 시안·핑크 네온은 가장자리 포인트로만 남겨 X·IG 와 시인성을 맞춘다.
  var MEMBER_TIKTOK_ICON_SVG = (SNS_ICON_SVG.tiktok || "").replace('fill="#FFFFFF"', 'fill="#111111"');
  var YT_EMBED = "https://www.youtube-nocookie.com/embed/";
  // 팀·공연 정보 제공(제보) 폼 — JA·KO 분리.
  var SUBMIT_FORM_URLS = {
    ja: "https://docs.google.com/forms/d/e/1FAIpQLSfGY_mfImCZCNV07A-0_dr1XdZcYJvfKLwjx_r_TARjZhWDHw/viewform",
    ko: "https://docs.google.com/forms/d/e/1FAIpQLSd1yY03unu7jd47t-vM6_wJbeZUxZnGIydfYOcnZ_qrkrmQfg/viewform"
  };
  function submitFormUrl() {
    return SUBMIT_FORM_URLS[getLang()] || SUBMIT_FORM_URLS.ja;
  }
  // 아티스트별 오시 게시판 — 승인된 팀이면 게시판으로, 미개설 팀이면 게시판장 신청 안내로 연결.
  var BOARDS_URL = "data/oshi_boards.json";
  var BOARD_PAGE = "oshi-board.html";
  var GENRE_KO = {
    "ロック": "록",
    "ガールズロック": "걸즈록",
    "アイドルロック": "아이돌록",
    "かわいい系": "귀여운 계",
    "王道系": "왕도계",
    "エモ": "에모",
    "ダンス": "댄스",
    "ボーカル": "보컬"
  };
  var LINK_ORDER = ["x", "official", "site", "link", "youtube", "instagram", "tiktok", "shop"];
  // 💗 오시(최애 팀) 등록 — idol-stay.html 의 내 오시 바와 같은 localStorage 키를 쓴다.
  var OSHI_KEY = "oshi:v1";

  var I18N = {
    ko: {
      kicker: "오시스테 · 출연팀 프로필",
      loading: "팀 정보를 불러오는 중…",
      close: "닫기",
      base: "활동 거점",
      members: "멤버",
      memberSection: "👥 멤버",
      memberX: "X 프로필",
      privacyNotice: "초등학생 멤버의 개인정보 보호를 위해 사진과 멤버 X 링크는 싣지 않습니다.",
      count: function (n) { return n + "명"; },
      cta: "이 팀의 다른 공연 보기",
      xSearch: "X에서 검색",
      report: "팀 정보 제보하기",
      oshiAdd: "💗 오시 등록",
      oshiOn: "💗 오시 중",
      oshiToggleAria: function (name, on) { return on ? name + " 오시 해제" : name + " 오시 등록"; },
      boardOpen: "💬 오시 게시판",
      boardApply: "👑 게시판장 신청",
      note: "공개 공식 정보 기준 · 최신 정보는 공식 링크에서 확인해 주세요.",
      missing: "아직 등록된 공식 프로필 정보가 없어요. 제보해 주시면 반영할게요!",
      error: "팀 정보를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.",
      videoTitle: "🎬 대표곡 미리보기",
      videoPlay: "여기서 재생",
      videoOpen: "▶ YouTube에서 열기",
      videoNote: "클릭하면 이 자리에서 바로 재생돼요. 영상은 YouTube에서 불러와요.",
      chekiTitle: "📸 체키·특전회 요금",
      chekiSource: "공식 안내 ↗",
      chekiMeta: "상시 요금 기준 · 공연별 변동 가능",
      chekiAria: function (name) { return name + " 체키·특전회 요금"; },
      snsAria: function (name, label) { return name + " " + label + " 공식 계정"; },
      videoKinds: {
        official_mv: "공식 MV", official_live: "공식 라이브 영상", official_live_mv: "공식 라이브·MV",
        official_lyric_video: "공식 가사 영상", official_image_movie: "공식 이미지 무비",
        official_song_video: "공식 영상"
      },
      links: {
        x: "X", official: "공식 사이트", site: "공식 사이트", link: "공식 링크", youtube: "YouTube",
        instagram: "Instagram", tiktok: "TikTok", shop: "공식 숍", other: "링크"
      },
      genders: { male: "남성", female: "여성", mixed: "혼성" },
      categories: { underground: "지하", major: "메이저" },
      types: { artist: "아티스트", character: "캐릭터", celebrity: "셀럽" },
      rankPartial: "일부",
      rankTeamAria: function (name, rank) { return name + " 그룹 팔로워 랭킹 " + rank + "위 · 랭킹 페이지에서 보기"; },
      rankMemberAria: function (name, rank, followers) { return name + " 팔로워 " + followers + "명 · 전체 " + rank + "위"; },
      rankMemberPlatAria: function (name, label, followers, rank) { return name + " " + label + " 팔로워 " + followers + "명 · " + label + " 전체 " + rank + "위"; },
      memberSnsAria: function (name, label) { return name + " " + label + " 프로필"; },
      rankDeltaUp: function (n) { return "전주 대비 " + n + "위 상승"; },
      rankDeltaDown: function (n) { return "전주 대비 " + n + "위 하락"; },
      rankDeltaSame: "전주 대비 순위 변동 없음",
      rankDeltaNew: "전주 대비 신규 진입"
    },
    ja: {
      kicker: "推しステ・出演チーム",
      loading: "チーム情報を読み込み中…",
      close: "閉じる",
      base: "活動拠点",
      members: "メンバー",
      memberSection: "👥 メンバー",
      memberX: "X プロフィール",
      privacyNotice: "小学生メンバーのプライバシー保護のため、写真とメンバーのXリンクは掲載していません。",
      count: function (n) { return n + "人"; },
      cta: "このチームの他の公演を見る",
      xSearch: "Xで検索",
      report: "チーム情報を提供",
      oshiAdd: "💗 推し登録",
      oshiOn: "💗 推し中",
      oshiToggleAria: function (name, on) { return on ? name + "の推しを解除" : name + "を推し登録"; },
      boardOpen: "💬 推し掲示板",
      boardApply: "👑 管理人に申請",
      note: "公開公式情報をもとに掲載・最新情報は公式リンクで確認してください。",
      missing: "公式プロフィール情報はまだ登録されていません。情報提供お待ちしています！",
      error: "チーム情報を読み込めませんでした。時間をおいて再度お試しください。",
      videoTitle: "🎬 代表曲MV",
      videoPlay: "ここで再生",
      videoOpen: "▶ YouTubeで開く",
      videoNote: "クリックするとこの場所で再生されます。動画はYouTubeから読み込みます。",
      chekiTitle: "📸 チェキ・特典会料金",
      chekiSource: "公式案内 ↗",
      chekiMeta: "常時料金基準・公演により変動あり",
      chekiAria: function (name) { return name + " チェキ・特典会料金"; },
      snsAria: function (name, label) { return name + " 公式" + label; },
      videoKinds: {
        official_mv: "公式MV", official_live: "公式ライブ映像", official_live_mv: "公式ライブ・MV",
        official_lyric_video: "公式リリックビデオ", official_image_movie: "公式イメージムービー",
        official_song_video: "公式動画"
      },
      links: {
        x: "X", official: "公式サイト", site: "公式サイト", link: "公式リンク", youtube: "YouTube",
        instagram: "Instagram", tiktok: "TikTok", shop: "公式ショップ", other: "リンク"
      },
      genders: { male: "男性", female: "女性", mixed: "混成" },
      categories: { underground: "地下", major: "メジャー" },
      types: { artist: "アーティスト", character: "キャラクター", celebrity: "セレブ" },
      rankPartial: "一部",
      rankTeamAria: function (name, rank) { return name + " グループフォロワーランキング " + rank + "位・ランキングページで見る"; },
      rankMemberAria: function (name, rank, followers) { return name + " フォロワー " + followers + "人・全体 " + rank + "位"; },
      rankMemberPlatAria: function (name, label, followers, rank) { return name + " " + label + " フォロワー " + followers + "人・" + label + " 全体 " + rank + "位"; },
      memberSnsAria: function (name, label) { return name + " " + label + " プロフィール"; },
      rankDeltaUp: function (n) { return "前週比 " + n + "位上昇"; },
      rankDeltaDown: function (n) { return "前週比 " + n + "位下落"; },
      rankDeltaSame: "前週比 順位変動なし",
      rankDeltaNew: "前週比 新規ランクイン"
    }
  };

  var overlay = null;
  var sheet = null;
  var content = null;
  var closeBtn = null;
  var hideTimer = null;
  // 모달이 완전히 닫힌 뒤(숨김 처리된 뒤)에 실행할 콜백 — 「이 팀의 다른 공연 보기」가
  // 닫히는 중인 팝업에 가려 스크롤이 먹히지 않게 하는 용도.
  var pendingAfterClose = null;
  var current = null;
  var lastTrigger = null;
  var teamMap = null;
  var teamsPromise = null;
  var videoMap = null;
  var videosPromise = null;
  var boardMap = null;
  var boardsPromise = null;
  var chekiMap = null;
  var chekiPromise = null;
  var socialMap = null;
  var socialPromise = null;
  var socialError = false;
  var followerTeamMap = null;         // teamKey / normName(name) / 별칭 정규화 키 -> 그룹 랭킹 레코드
  var teamAliasMap = null;            // 별칭 정규화 키 -> 정본 정규화 키 (team_alias_index.json)
  var aliasPromise = null;
  var followerMemberByHandle = null;  // handle(소문자) -> 멤버 랭킹 레코드
  var followerMemberByKey = null;     // teamKey|normName(name) -> 멤버 랭킹 레코드(handle 없는 프로필용 폴백)
  var followerComparedTo = null;      // 랭킹 문서의 comparedTo(비교 기준일) — 있을 때만 ▲/▼ 등락 표시
  var followersPromise = null;
  var memberSnsByHandle = null;       // handle(소문자) -> idol_member_sns.json 멤버 레코드
  var memberSnsByIgUrl = null;        // instagramUrl 키 -> 레코드(X 핸들이 없는 멤버 폴백 조인)
  var memberSnsByTtUrl = null;        // tiktokUrl 키 -> 레코드(같은 폴백)
  var memberSnsRanks = null;          // { x: Map(handle -> 순위), instagram: …, tiktok: … } 표준 경쟁 순위
  var memberSnsPromise = null;
  var snsNotFoundMap = null;          // { member: { instagram: Set(urlKey), tiktok: Set(urlKey) }, team: { … } }
  var snsNotFoundPromise = null;
  var snsNotFoundError = false;
  var langObserver = null;

  function getLang() {
    return document.documentElement.getAttribute("data-lang") === "ja" ? "ja" : "ko";
  }

  function t() {
    return I18N[getLang()] || I18N.ko;
  }

  /* Python _norm_name 과 같은 규칙: NFKC 소문자 + 문자·숫자만 남김 */
  function normName(text) {
    try {
      return String(text || "")
        .normalize("NFKC")
        .toLowerCase()
        .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, "");
    } catch (err) {
      return String(text || "").toLowerCase().replace(/\s+/g, "");
    }
  }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function initialsOf(name) {
    var s = String(name || "").trim();
    if (!s) return "?";
    if (/^[A-Za-z]/.test(s)) {
      var parts = s.replace(/[^A-Za-z0-9\s]/g, " ").split(/\s+/).filter(Boolean);
      if (parts.length >= 2) return (parts[0].charAt(0) + parts[1].charAt(0)).toUpperCase();
      return s.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase() || s.slice(0, 2).toUpperCase();
    }
    var chars = Array.from(s.replace(/\s+/g, ""));
    return chars.slice(0, 2).join("") || "?";
  }

  function splitList(value) {
    if (Array.isArray(value)) {
      return value.map(function (v) { return String(v || "").trim(); }).filter(Boolean);
    }
    if (typeof value === "string") {
      return value.split("|").map(function (v) { return v.trim(); }).filter(Boolean);
    }
    return [];
  }

  function safeUrl(url) {
    var s = String(url || "").trim();
    if (/^https?:\/\//i.test(s)) return s;
    if (/^assets\//.test(s)) return s;
    return "";
  }

  function loadTeams() {
    if (teamMap) return Promise.resolve(teamMap);
    if (!teamsPromise) {
      // no-cache: ETag 조건부 재검증(안 바뀌면 304, 바뀌면 즉시 최신본) — 새벽 전수 갱신 뒤 옛 캐시가 남지 않게 한다.
      teamsPromise = sharedJsonDoc(DATA_URL, function () {
        return fetch(DATA_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var map = new Map();
          var teams = (doc && doc.teams) || [];
          for (var i = 0; i < teams.length; i++) {
            var team = teams[i];
            if (!team || !team.name) continue;
            map.set(normName(team.name), team);
          }
          // 별칭(aliases)은 정본 레코드로 매칭한다 — 예: 'J.Y. Park (박진영)' 카드 → 'J.Y. Park' 프로필.
          // 카드 라벨과 같은 이름의 자리표시 행이 있어도 별칭이 이기도록 두 번째 패스에서 덮어쓴다.
          for (var j = 0; j < teams.length; j++) {
            var canon = teams[j];
            if (!canon || !Array.isArray(canon.aliases)) continue;
            for (var k = 0; k < canon.aliases.length; k++) {
              var akey = normName(canon.aliases[k]);
              if (akey) map.set(akey, canon);
            }
          }
          teamMap = map;
          return map;
        })
        .catch(function (err) {
          teamsPromise = null;
          throw err;
        });
    }
    return teamsPromise;
  }

  /* 대표곡 영상은 모달을 처음 열 때 1회만 받아 둔다. 실패해도 프로필 카드는 그대로 보인다. */
  function loadVideos() {
    if (videoMap) return Promise.resolve(videoMap);
    if (!videosPromise) {
      videosPromise = sharedJsonDoc(VIDEOS_URL, function () {
        return fetch(VIDEOS_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var map = new Map();
          var teams = (doc && doc.teams) || [];
          for (var i = 0; i < teams.length; i++) {
            var v = teams[i];
            if (!v || !v.videoId) continue;
            if (v.teamKey) map.set(String(v.teamKey), v);
            if (v.name) map.set(normName(v.name), v);
          }
          videoMap = map;
          return map;
        })
        .catch(function (err) {
          videosPromise = null;
          throw err;
        });
    }
    return videosPromise;
  }

  /* 오시 게시판 목록(승인된 팀) — 모달을 열 때 1회만 lazy fetch. 실패해도 모달은 그대로. */
  function loadBoards() {
    if (boardMap) return Promise.resolve(boardMap);
    if (!boardsPromise) {
      boardsPromise = sharedJsonDoc(BOARDS_URL, function () {
        return fetch(BOARDS_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var map = new Map();
          var boards = (doc && doc.boards) || [];
          for (var i = 0; i < boards.length; i++) {
            var b = boards[i];
            if (b && b.teamKey) map.set(String(b.teamKey), b);
          }
          boardMap = map;
          return map;
        })
        .catch(function (err) {
          boardsPromise = null;
          throw err;
        });
    }
    return boardsPromise;
  }

  function findBoard(name) {
    if (!boardMap) return null;
    var key = normName(name);
    if (!key) return null;
    if (boardMap.has(key)) return boardMap.get(key);
    var keys = Array.from(boardMap.keys());
    for (var i = 0; i < keys.length; i++) {
      if (normName(keys[i]) === key) return boardMap.get(keys[i]);
    }
    return null;
  }

  /* 📸 체키·특전권 요금표 — 모달을 열 때 1회만 lazy fetch. 공식 출처 URL 이 있고 가격이 확인된 팀만 싣는다. */
  function loadCheki() {
    if (chekiMap) return Promise.resolve(chekiMap);
    if (!chekiPromise) {
      chekiPromise = sharedJsonDoc(CHEKI_URL, function () {
        return fetch(CHEKI_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var map = new Map();
          var teams = (doc && doc.teams && typeof doc.teams === "object") ? doc.teams : {};
          Object.keys(teams).forEach(function (key) {
            var entry = teams[key];
            if (!entry || !Array.isArray(entry.items) || !entry.items.length) return;
            if (!/^https:\/\//i.test(String(entry.sourceUrl || ""))) return;
            var valid = entry.items.filter(function (it) {
              var price = it ? Number(it.priceJpy) : NaN;
              return it && isFinite(price) && price > 0 && (it.labelJa || it.labelKo);
            });
            if (!valid.length) return;
            var clean = { entry: entry, items: valid };
            if (key) map.set(String(key), clean);
            if (entry.name) map.set(normName(entry.name), clean);
          });
          chekiMap = map;
          return map;
        })
        .catch(function (err) {
          chekiPromise = null;
          throw err;
        });
    }
    return chekiPromise;
  }

  function findCheki(name) {
    if (!chekiMap) return null;
    var key = normName(name);
    if (!key) return null;
    return chekiMap.get(key) || null;
  }

  /* 🔗 팀 공식 SNS 통합 목록(data/team_social.json) — 모달·단독 카드에서 1회만 lazy fetch.
   *    teamKey(_norm_name) 기준 { teamKey: { name, x, instagram, youtube, mv, ... } }. */
  function loadSocial() {
    if (socialMap) return Promise.resolve(socialMap);
    if (!socialPromise) {
      // no-cache: 팀 소셜 시트 병합본이 갱신되면 ETag 재검증으로 즉시 최신을 받는다.
      socialPromise = sharedJsonDoc(SOCIAL_URL, function () {
        return fetch(SOCIAL_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var map = new Map();
          var teams = (doc && doc.teams && typeof doc.teams === "object") ? doc.teams : {};
          Object.keys(teams).forEach(function (key) {
            var entry = teams[key];
            if (!entry || typeof entry !== "object") return;
            var k = String(key || "");
            if (k) map.set(k, entry);
            if (entry.name) map.set(normName(entry.name), entry);
          });
          socialMap = map;
          socialError = false;
          return map;
        })
        .catch(function (err) {
          socialPromise = null;
          socialError = true;
          throw err;
        });
    }
    return socialPromise;
  }

  /* 팀명·정본 이름·별칭(aliases) 순으로 team_social.json 항목을 찾는다. */
  function findSocial(name, team) {
    if (!socialMap) return null;
    var keys = [normName(name)];
    if (team) {
      if (team.name) keys.push(normName(team.name));
      if (Array.isArray(team.aliases)) {
        team.aliases.forEach(function (a) { keys.push(normName(a)); });
      }
    }
    for (var i = 0; i < keys.length; i++) {
      if (keys[i] && socialMap.has(keys[i])) return socialMap.get(keys[i]);
    }
    return null;
  }

  /* 🏷 별칭 인덱스(data/team_alias_index.json) — 랭킹 데이터와 함께 1회만 lazy fetch.
   *    실패(404 등)해도 배지 매칭만 건너뛰고 랭킹·모달 동작은 그대로 유지한다. */
  function loadAliasIndex() {
    if (teamAliasMap) return Promise.resolve(teamAliasMap);
    if (!aliasPromise) {
      aliasPromise = sharedJsonDoc(ALIAS_URL, function () {
        return fetch(ALIAS_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var map = new Map();
          var al = (doc && doc.aliases && typeof doc.aliases === "object") ? doc.aliases : {};
          Object.keys(al).forEach(function (k) {
            if (k && al[k]) map.set(String(k), String(al[k]));
          });
          teamAliasMap = map;
          return map;
        })
        .catch(function (err) {
          aliasPromise = null;
          throw err;
        });
    }
    return aliasPromise;
  }

  /* 🏆 랭킹 데이터(data/idol_member_followers.json) — 모달을 열 때 1회만 lazy fetch.
   *    실패해도 모달의 기본 동작(프로필 표시)은 그대로 유지한다. */
  function loadFollowers() {
    if (followerTeamMap) return Promise.resolve(followerTeamMap);
    if (!followersPromise) {
      followersPromise = sharedJsonDoc(FOLLOWERS_URL, function () {
        return fetch(FOLLOWERS_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          if (!doc || !Array.isArray(doc.members) || !Array.isArray(doc.teams)) {
            throw new Error("bad schema");
          }
          var tmap = new Map();
          (doc.teams || []).forEach(function (t) {
            if (!t || typeof t !== "object") return;
            if (t.followersSum === null || t.followersSum === undefined) return;
            if (!isFinite(Number(t.followersSum))) return;
            if (t.teamKey) {
              tmap.set(String(t.teamKey), t);
              var tkn = normName(t.teamKey);
              if (tkn) tmap.set(tkn, t);
            }
            if (t.name) tmap.set(normName(t.name), t);
          });
          var mmap = new Map();
          var kmap = new Map();
          (doc.members || []).forEach(function (m) {
            if (!m || typeof m !== "object") return;
            if (m.followers === null || m.followers === undefined) return;
            if (!isFinite(Number(m.followers))) return;
            var h = String(m.handle || "").toLowerCase();
            if (h) mmap.set(h, m);
            if (m.teamKey) {
              var tk = String(m.teamKey);
              if (m.name) kmap.set(tk + "|" + normName(m.name), m);
              if (m.nameKo) kmap.set(tk + "|" + normName(m.nameKo), m);
            }
          });
          followerMemberByHandle = mmap;
          followerMemberByKey = kmap;
          followerComparedTo = doc.comparedTo ? String(doc.comparedTo) : null;
          // 별칭 인덱스(선택) — 실패해도 랭킹 자체는 그대로 쓴다. 별칭 키 → 정본 랭킹 레코드로 이어 준다.
          return loadAliasIndex().catch(function () { return null; }).then(function (al) {
            if (al && al.size) {
              al.forEach(function (ckey, akey) {
                if (akey && ckey && !tmap.has(akey) && tmap.has(ckey)) tmap.set(akey, tmap.get(ckey));
              });
            }
            followerTeamMap = tmap;
            return tmap;
          });
        })
        .catch(function (err) {
          followersPromise = null;
          throw err;
        });
    }
    return followersPromise;
  }

  function findTeamRank(team, name) {
    if (!followerTeamMap) return null;
    var keys = [];
    if (team && team.teamKey) keys.push(String(team.teamKey));
    if (team && team.name) keys.push(normName(team.name));
    keys.push(normName(name));
    if (team && Array.isArray(team.aliases)) {
      team.aliases.forEach(function (a) { keys.push(normName(a)); });
    }
    for (var i = 0; i < keys.length; i++) {
      if (keys[i] && followerTeamMap.has(keys[i])) return followerTeamMap.get(keys[i]);
    }
    return null;
  }

  /* ── 📊 멤버별 SNS 팔로워·플랫폼별 순위 (2026-12-31 세나님 #118458) ──
   * data/idol_member_sns.json 의 전 멤버(6,996명)를 기준으로 플랫폼마다 표준 경쟁 순위를 계산한다.
   *  - 동률은 공동 순위, 다음 순위는 건너뛴다(1 · 2 · 2 · 4).
   *  - 수집하지 못한 플랫폼은 null(미수집) — 순위·배지에서 뺀다(0 으로 표시하지 않는다).
   *  - 실패해도 모달 기본 동작은 그대로(X 랭킹 배지 하나로 폴백). */
  function snsUrlKey(url) {
    var s = String(url || "").trim().toLowerCase();
    if (!/^https?:\/\//.test(s)) return "";
    return s.replace(/^https?:\/\//, "").replace(/^www\./, "").replace(/[?#].*$/, "").replace(/\/+$/, "");
  }

  function competitionRanks(members, key) {
    var vals = [];
    (members || []).forEach(function (m) {
      if (!m || typeof m !== "object") return;
      var h = String(m.handle || "").toLowerCase();
      if (!h) return;
      var raw = m[key];
      if (raw === null || raw === undefined || raw === "") return;
      var v = Number(raw);
      if (!isFinite(v) || v <= 0) return;
      vals.push({ h: h, v: v });
    });
    vals.sort(function (a, b) {
      if (b.v !== a.v) return b.v - a.v;
      return a.h < b.h ? -1 : (a.h > b.h ? 1 : 0);
    });
    var map = new Map();
    var prev = null, rank = 0;
    for (var i = 0; i < vals.length; i++) {
      if (prev === null || vals[i].v !== prev) { rank = i + 1; prev = vals[i].v; }
      if (!map.has(vals[i].h)) map.set(vals[i].h, rank);
    }
    return map;
  }

  function loadMemberSns() {
    if (memberSnsByHandle) return Promise.resolve(memberSnsByHandle);
    if (!memberSnsPromise) {
      memberSnsPromise = sharedJsonDoc(MEMBER_SNS_URL, function () {
        return fetch(MEMBER_SNS_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          if (!doc || !Array.isArray(doc.members)) throw new Error("bad schema");
          var byHandle = new Map(), byIg = new Map(), byTt = new Map();
          doc.members.forEach(function (r) {
            if (!r || typeof r !== "object") return;
            var h = String(r.handle || "").toLowerCase();
            if (h) byHandle.set(h, r);
            var ig = snsUrlKey(r.instagramUrl);
            if (ig && !byIg.has(ig)) byIg.set(ig, r);
            var tt = snsUrlKey(r.tiktokUrl);
            if (tt && !byTt.has(tt)) byTt.set(tt, r);
          });
          var ranks = {};
          MEMBER_SNS_PLATS.forEach(function (p) { ranks[p] = competitionRanks(doc.members, p); });
          memberSnsRanks = ranks;
          memberSnsByHandle = byHandle;
          memberSnsByIgUrl = byIg;
          memberSnsByTtUrl = byTt;
          return byHandle;
        })
        .catch(function (err) {
          memberSnsPromise = null;
          throw err;
        });
    }
    return memberSnsPromise;
  }

  /* 멤버 프로필 → idol_member_sns.json 레코드. X 핸들 우선, 없으면 IG/TikTok 프로필 URL 로 조인. */
  function findMemberSnsRecord(m) {
    if (!m || !memberSnsByHandle) return null;
    var h = handleFromXUrl(m.xUrl);
    if (h && memberSnsByHandle.has(h)) return memberSnsByHandle.get(h);
    var ig = snsUrlKey(m.instagramUrl);
    if (ig && memberSnsByIgUrl && memberSnsByIgUrl.has(ig)) return memberSnsByIgUrl.get(ig);
    var tt = snsUrlKey(m.tiktokUrl);
    if (tt && memberSnsByTtUrl && memberSnsByTtUrl.has(tt)) return memberSnsByTtUrl.get(tt);
    return null;
  }

  function memberSnsRankOf(rec, plat) {
    if (!rec || !memberSnsRanks) return null;
    var map = memberSnsRanks[plat];
    if (!map) return null;
    var h = String(rec.handle || "").toLowerCase();
    return (h && map.has(h)) ? map.get(h) : null;
  }

  /* ── 🧹 죽은 SNS 링크(not_found 확정) 자동 숨김 (2026-12-31 세나님 #118766~#118800 · #118821) ──
   * data/sns_not_found.json 의 URL(수집 결과 status=not_found 확정분만)과 같은 링크의 아이콘 버튼은
   * 팀 공식 SNS(team) · 멤버 개인 SNS(member) 모두 숨긴다. failed/private/pending·교정된 URL 은 목록에 없다. */
  function loadSnsNotFound() {
    if (snsNotFoundMap) return Promise.resolve(snsNotFoundMap);
    if (!snsNotFoundPromise) {
      snsNotFoundPromise = sharedJsonDoc(SNS_NOT_FOUND_URL, function () {
        return fetch(SNS_NOT_FOUND_URL, { cache: "no-cache" })
          .then(function (res) {
            if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?"));
            return res.json();
          });
      })
        .then(function (doc) {
          var out = { member: {}, team: {} };
          ["member", "team"].forEach(function (scope) {
            var src = (doc && doc[scope]) || {};
            ["instagram", "tiktok"].forEach(function (plat) {
              var set = new Set();
              (Array.isArray(src[plat]) ? src[plat] : []).forEach(function (u) {
                var k = snsUrlKey(u);
                if (k) set.add(k);
              });
              out[scope][plat] = set;
            });
          });
          snsNotFoundMap = out;
          snsNotFoundError = false;
          return out;
        })
        .catch(function (err) {
          snsNotFoundPromise = null;
          snsNotFoundError = true;
          throw err;
        });
    }
    return snsNotFoundPromise;
  }

  function isSnsNotFound(scope, plat, url) {
    if (!snsNotFoundMap || !url) return false;
    var set = snsNotFoundMap[scope] && snsNotFoundMap[scope][plat];
    if (!set) return false;
    var k = snsUrlKey(url);
    return !!k && set.has(k);
  }

  /* xUrl → X 핸들(소문자). 프로필 URL 이 아니면 빈 문자열. */
  function handleFromXUrl(url) {
    var s = String(url || "").trim();
    if (!s) return "";
    var m = s.match(/^https?:\/\/(?:www\.|mobile\.)?(?:x|twitter)\.com\/([A-Za-z0-9_]{1,30})(?:[\/?#]|$)/i);
    if (!m) return "";
    var h = m[1].toLowerCase();
    if (h === "i" || h === "intent" || h === "search" || h === "home" || h === "share") return "";
    return h;
  }

  function findMemberRank(m, team, name) {
    if (!followerMemberByHandle) return null;
    var h = handleFromXUrl(m && m.xUrl);
    if (h && followerMemberByHandle.has(h)) return followerMemberByHandle.get(h);
    var tkeys = [];
    if (team) {
      if (team.teamKey) tkeys.push(String(team.teamKey));
      if (team.name) tkeys.push(normName(team.name));
    }
    if (name) tkeys.push(normName(name));
    for (var i = 0; i < tkeys.length; i++) {
      var tk = tkeys[i];
      if (!tk) continue;
      var k1 = tk + "|" + normName(m && m.name);
      if (followerMemberByKey.has(k1)) return followerMemberByKey.get(k1);
      var k2 = tk + "|" + normName(m && m.nameKo);
      if (followerMemberByKey.has(k2)) return followerMemberByKey.get(k2);
    }
    return null;
  }

  /* 랭킹 페이지와 같은 축약 표기: 46만 / 46万 · 4.2K · 9,523 */
  function compactFollowers(n, lang) {
    if (n === null || n === undefined || n === "") return "";
    var v = Number(n);
    if (!isFinite(v) || v < 0) return "";
    if (v >= 10000) {
      var man = v / 10000;
      var txt = man >= 100 ? String(Math.round(man)) : man.toFixed(1).replace(/\.0$/, "");
      return txt + (lang === "ja" ? "万" : "만");
    }
    if (v >= 1000) return (v / 1000).toFixed(1).replace(/\.0$/, "") + "K";
    return exactFollowers(v);
  }

  function exactFollowers(n) {
    var v = Number(n);
    if (!isFinite(v)) return "";
    return String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  }

  /* 📈 전주 대비 순위 등락 배지 — comparedTo(비교 기준일)가 있을 때만 ▲3 / ▼2 / — / NEW 를 붙인다. */
  function teamRankDeltaEl(teamRank, lang) {
    var tr = I18N[lang] || I18N.ko;
    if (!followerComparedTo || !teamRank) return null;
    if (teamRank.isNew === true) {
      var nw = el("span", "tc-rank-delta new", "NEW");
      nw.setAttribute("aria-label", tr.rankDeltaNew);
      return nw;
    }
    var d = teamRank.rankDelta;
    if (d === null || d === undefined || !isFinite(Number(d))) return null;
    d = Math.round(Number(d));
    if (d > 0) {
      var up = el("span", "tc-rank-delta up", "▲" + d);
      up.setAttribute("aria-label", tr.rankDeltaUp(d));
      return up;
    }
    if (d < 0) {
      var down = el("span", "tc-rank-delta down", "▼" + Math.abs(d));
      down.setAttribute("aria-label", tr.rankDeltaDown(Math.abs(d)));
      return down;
    }
    var same = el("span", "tc-rank-delta same", "—");
    same.setAttribute("aria-label", tr.rankDeltaSame);
    return same;
  }

  /* 그룹 헤더의 🏆 랭킹 배지 — 탭하면 랭킹 페이지의 해당 그룹 필터로 이동(KO/JA 자동 분기). */
  function makeTeamRankBadge(teamRank, team, name, lang) {
    var tr = I18N[lang] || I18N.ko;
    var teamKey = teamRank.teamKey || normName(teamRank.name || name);
    var href = "ranking.html?team=" + encodeURIComponent(teamKey);
    if (lang === "ja") href += "&lang=ja";
    var a = el("a", "tc-badge tc-badge--rank");
    a.href = href;
    a.setAttribute("data-rank-team", teamKey);
    var display = (lang === "ko" && team && team.nameKo) ? team.nameKo : (teamRank.name || name);
    a.setAttribute("aria-label", tr.rankTeamAria(display, teamRank.rank));
    a.appendChild(el("span", "tc-rank-icon", "🏆"));
    a.appendChild(el("span", "tc-rank-text", "#" + teamRank.rank + " · " + compactFollowers(teamRank.followersSum, lang)));
    var deltaEl = teamRankDeltaEl(teamRank, lang);
    if (deltaEl) a.appendChild(deltaEl);
    if (teamRank.partial) a.appendChild(el("span", "tc-rank-partial", tr.rankPartial));
    return a;
  }

  /* 공식 SNS 링크 목록 — 1차 team_social.json, 없으면 기존 team.links 로 폴백.
   * 각 값은 http(s) URL 만 통과시킨다. */
  function snsLinksFor(name, team) {
    var social = findSocial(name, team);
    var links = (team && team.links && typeof team.links === "object") ? team.links : {};
    var out = [];
    SNS_DEFS.forEach(function (def) {
      var fromSocial = safeUrl(social ? social[def.key] : "");
      var fromLinks = safeUrl(links[def.key]);
      var url = /^https?:\/\//i.test(fromSocial) ? fromSocial
        : (/^https?:\/\//i.test(fromLinks) ? fromLinks : "");
      if (!url) return;
      // 🧹 not_found 확정 죽은 링크는 팀 공식 아이콘 버튼에서 숨긴다(교정된 URL·pending/private 는 유지).
      if (isSnsNotFound("team", def.key, url)) return;
      out.push({ key: def.key, label: def.label, url: url });
    });
    return out;
  }

  function snsAriaLabel(name, label) {
    var tr = t();
    if (typeof tr.snsAria === "function") return tr.snsAria(name, label);
    return name + " " + label;
  }

  /* 팀 프로필 모달 — X · Instagram · YouTube · TikTok 공식 아이콘 버튼 줄.
   *  돌려주는 값은 이 줄에 이미 실은 link key 목록(기존 tc-link 텍스트 버튼에서 제외해 중복을 막는다). */
  function renderSnsLinks(body, name, team) {
    var list = snsLinksFor(name, team);
    if (!list.length) return [];
    var box = el("div", "tc-sns");
    list.forEach(function (item) {
      var a = document.createElement("a");
      a.className = "tc-sns-btn tc-sns-btn--" + item.key;
      a.href = item.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.setAttribute("data-sns", item.key);
      a.setAttribute("aria-label", snsAriaLabel(name, item.label));
      a.setAttribute("title", item.label);
      a.innerHTML = SNS_ICON_SVG[item.key] || "";
      box.appendChild(a);
    });
    body.appendChild(box);
    return list.map(function (x) { return x.key; });
  }

  function makeBoardCta(name) {
    var tr = t();
    var board = findBoard(name);
    var key = (board && board.teamKey) ? String(board.teamKey) : normName(name);
    var a = el("a", "tc-board-btn" + (board ? " is-open" : ""));
    a.href = BOARD_PAGE + "?team=" + encodeURIComponent(key || name);
    a.textContent = board ? tr.boardOpen : tr.boardApply;
    a.setAttribute("data-board-state", board ? "open" : "unopened");
    return a;
  }

  function readOshiList() {
    try {
      var raw = localStorage.getItem(OSHI_KEY);
      var arr = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(arr)) return [];
      var out = [];
      arr.forEach(function (v) {
        var k = String(v == null ? "" : v).trim();
        if (k && out.indexOf(k) < 0) out.push(k);
      });
      return out;
    } catch (err) { return []; }
  }

  function writeOshiList(list) {
    try { localStorage.setItem(OSHI_KEY, JSON.stringify(list || [])); } catch (err) {}
    try {
      if (document.dispatchEvent && typeof CustomEvent !== "undefined") {
        document.dispatchEvent(new CustomEvent("oshiste:oshi-change", { detail: { oshi: (list || []).slice() } }));
      }
    } catch (err) {}
  }

  function oshiKeyOf(name, team) {
    return normName((team && team.name) || name || "");
  }

  function isOshiKey(key) {
    return !!key && readOshiList().indexOf(key) >= 0;
  }

  function toggleOshiKey(key) {
    if (!key) return false;
    var list = readOshiList();
    var i = list.indexOf(key);
    if (i >= 0) list.splice(i, 1);
    else list.push(key);
    writeOshiList(list);
    return list.indexOf(key) >= 0;
  }

  function makeOshiToggle(team, name) {
    var tr = t();
    var lang = getLang();
    var key = oshiKeyOf(name, team);
    var on = isOshiKey(key);
    var displayName = (lang === "ko" && team && team.nameKo) ? team.nameKo : ((team && team.name) || name);
    var btn = el("button", "tc-oshi-btn" + (on ? " on" : ""), on ? tr.oshiOn : tr.oshiAdd);
    btn.type = "button";
    btn.setAttribute("data-oshi-team", key);
    btn.setAttribute("aria-pressed", on ? "true" : "false");
    btn.setAttribute("aria-label", tr.oshiToggleAria(displayName, on));
    btn.addEventListener("click", function () {
      if (!key) return;
      toggleOshiKey(key);
      renderModal();
    });
    return btn;
  }

  function ensureModal() {
    if (overlay) return;
    overlay = document.createElement("div");
    overlay.className = "tc-overlay";
    overlay.id = "team-card-overlay";
    overlay.hidden = true;

    sheet = document.createElement("div");
    sheet.className = "tc-sheet";
    sheet.setAttribute("role", "dialog");
    sheet.setAttribute("aria-modal", "true");
    sheet.setAttribute("aria-labelledby", "tc-name");
    sheet.setAttribute("tabindex", "-1");

    var handle = el("div", "tc-handle");
    handle.setAttribute("aria-hidden", "true");

    closeBtn = el("button", "tc-close", "×");
    closeBtn.type = "button";
    closeBtn.setAttribute("aria-label", t().close);

    content = el("div", "tc-content");

    sheet.appendChild(handle);
    sheet.appendChild(closeBtn);
    sheet.appendChild(content);
    overlay.appendChild(sheet);
    document.body.appendChild(overlay);

    overlay.addEventListener("click", function (e) {
      if (e.target === overlay) closeTeamCard();
    });
    closeBtn.addEventListener("click", function () { closeTeamCard(); });

    if (typeof MutationObserver !== "undefined") {
      langObserver = new MutationObserver(function () {
        if (current && overlay && !overlay.hidden) {
          closeBtn.setAttribute("aria-label", t().close);
          renderModal();
        }
      });
      langObserver.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["data-lang"]
      });
    }
  }

  function onKeydown(e) {
    if (!overlay || overlay.hidden) return;
    if (e.key === "Escape" || e.key === "Esc") {
      e.preventDefault();
      closeTeamCard();
      return;
    }
    if (e.key === "Tab") {
      var nodes = Array.prototype.slice.call(
        sheet.querySelectorAll('button, a[href], [tabindex]:not([tabindex="-1"])')
      ).filter(function (node) { return !node.disabled && node.offsetParent !== null; });
      if (!nodes.length) return;
      var first = nodes[0];
      var last = nodes[nodes.length - 1];
      if (e.shiftKey) {
        if (document.activeElement === first || !sheet.contains(document.activeElement)) {
          e.preventDefault();
          last.focus();
        }
      } else if (document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  function openTeamCard(rawName, trigger, fallback) {
    var name = String(rawName || "").trim();
    if (!name) return;
    ensureModal();
    if (!overlay) return;

    // GA4 team_popup_open — assets/ga4-events.js 가 이 이벤트를 받아 보낸다(없으면 아무 일도 없음).
    try {
      document.dispatchEvent(new CustomEvent("oshiste:team-card-open", { detail: { name: name } }));
    } catch (err) { /* CustomEvent 미지원 브라우저는 계측만 생략 */ }

    if (hideTimer) {
      clearTimeout(hideTimer);
      hideTimer = null;
    }
    pendingAfterClose = null;
    lastTrigger = trigger || null;
    current = {
      name: name,
      team: null,
      fallback: fallback || {},
      loading: true,
      error: false,
      video: null,
      videoOpen: false
    };
    closeBtn.setAttribute("aria-label", t().close);
    overlay.hidden = false;
    document.documentElement.classList.add("tc-open");
    renderModal();
    // 레이아웃을 한 번 계산한 뒤 열림 트랜지션을 건다.
    void overlay.offsetWidth;
    overlay.classList.add("tc-show");
    document.addEventListener("keydown", onKeydown);
    setTimeout(function () {
      if (closeBtn && overlay && !overlay.hidden) {
        try { closeBtn.focus({ preventScroll: true }); } catch (err) { closeBtn.focus(); }
      }
    }, 60);

    var requestedName = name;
    loadTeams().then(function (map) {
      if (!current || current.name !== requestedName) return;
      current.team = map.get(normName(requestedName)) || null;
      current.loading = false;
      current.error = false;
      renderModal();
      // 📊 멤버별 SNS 팔로워·플랫폼별 순위: 멤버 프로필이 있는 팀만 1회 lazy fetch, 도착하면 다시 그린다.
      if (current.team && Array.isArray(current.team.memberProfiles) && current.team.memberProfiles.length) {
        loadMemberSns().then(function () {
          if (!current || current.name !== requestedName) return;
          if (overlay && !overlay.hidden) renderModal();
        }).catch(function () { /* SNS 데이터 없이도 카드 기본 동작은 그대로 */ });
      }
    }).catch(function () {
      if (!current || current.name !== requestedName) return;
      current.loading = false;
      current.error = true;
      renderModal();
    });
    // 🧹 죽은 SNS 링크(not_found 확정) 목록: 로드되면 모달을 다시 그려 팀·멤버의 죽은 아이콘 버튼을 숨긴다.
    //    (실패해도 목록 없이 기존처럼 아이콘을 그대로 보여 준다)
    loadSnsNotFound().then(function () {
      if (!current || current.name !== requestedName) return;
      if (overlay && !overlay.hidden) renderModal();
    }).catch(function () { /* 목록 없이도 카드 기본 동작은 그대로 */ });
    // 대표곡 MV/라이브 영상: 모달을 열 때만 1회 lazy fetch. 없거나 실패해도 모달은 그대로.
    loadVideos().then(function (vmap) {
      if (!current || current.name !== requestedName) return;
      current.video = vmap.get(normName(requestedName)) || null;
      if (current.video) renderModal();
    }).catch(function () { /* 영상 데이터 없이도 프로필 카드는 동작 */ });
    // 오시 게시판(승인된 팀) 상태: 로드되면 버튼 라벨을 💬 오시 게시판 / 👑 게시판장 신청 으로 갱신.
    loadBoards().then(function () {
      if (!current || current.name !== requestedName) return;
      if (overlay && !overlay.hidden) renderModal();
    }).catch(function () { /* 게시판 목록 없이도 모달은 동작 */ });
    // 📸 체키·특전권 요금표: 로드되면 모달을 다시 그려 요금 박스를 넣는다. 없거나 실패해도 모달은 그대로.
    loadCheki().then(function () {
      if (!current || current.name !== requestedName) return;
      if (overlay && !overlay.hidden) renderModal();
    }).catch(function () { /* 요금표 없이도 모달은 동작 */ });
    // 🔗 팀 공식 SNS 통합 목록: 로드되면 모달을 다시 그려 공식 아이콘 버튼을 바로 띄운다.
    //    (실패해도 기존 team.links 폴백으로 모달은 그대로 동작)
    loadSocial().then(function () {
      if (!current || current.name !== requestedName) return;
      if (overlay && !overlay.hidden) renderModal();
    }).catch(function () { /* 소셜 목록 없이도 모달은 동작 */ });
    // 🏆 팔로워 랭킹: 로드되면 모달을 다시 그려 그룹 헤더·멤버 칸에 순위·팔로워 배지를 넣는다.
    //    (실패해도 배지 없이 카드 기본 동작은 그대로)
    loadFollowers().then(function () {
      if (!current || current.name !== requestedName) return;
      if (overlay && !overlay.hidden) renderModal();
    }).catch(function () { /* 랭킹 데이터 없이도 모달은 동작 */ });
  }

  function closeTeamCard(afterClose) {
    if (typeof afterClose === "function") {
      if (pendingAfterClose) {
        var prevDone = pendingAfterClose;
        pendingAfterClose = function () { prevDone(); afterClose(); };
      } else {
        pendingAfterClose = afterClose;
      }
    }
    if (!overlay || overlay.hidden) {
      var doneNow = pendingAfterClose;
      pendingAfterClose = null;
      if (doneNow) doneNow();
      return;
    }
    overlay.classList.remove("tc-show");
    document.documentElement.classList.remove("tc-open");
    document.removeEventListener("keydown", onKeydown);
    var trigger = lastTrigger;
    lastTrigger = null;
    current = null;
    if (trigger && document.contains(trigger)) {
      try { trigger.focus({ preventScroll: true }); } catch (err) { trigger.focus(); }
    }
    if (hideTimer) clearTimeout(hideTimer);
    hideTimer = setTimeout(function () {
      if (overlay && !overlay.classList.contains("tc-show")) overlay.hidden = true;
      hideTimer = null;
      var done = pendingAfterClose;
      pendingAfterClose = null;
      if (done) done();
    }, 260);
  }

  function addBadge(parent, label, cls) {
    if (!label) return;
    parent.appendChild(el("span", "tc-badge" + (cls ? " " + cls : ""), label));
  }

  function renderHero(team, name, badgesBox) {
    var lang = getLang();
    var tr = I18N[lang] || I18N.ko;
    var hero = el("div", "tc-hero");
    // KO 모드에서는 일본어 팀명을 한국어 음역(nameKo)으로 보여 준다.
    var displayName = (lang === "ko" && team && team.nameKo) ? team.nameKo : name;

    var ava = el("div", "tc-ava");
    // 2026-12-30 세나님 지시 #114992: 초등학생 팀(hidePhotosAndMemberX)은 팀 사진도 싣지 않는다.
    var photo = (team && team.hidePhotosAndMemberX !== true) ? safeUrl(team.photo) : "";
    var img = document.createElement("img");
    img.alt = "";
    img.loading = "eager";
    img.decoding = "async";
    if (photo) {
      if (/^https?:\/\//i.test(photo)) img.referrerPolicy = "no-referrer";
      img.addEventListener("error", function () { ava.classList.add("tc-ava-fallback"); });
      img.src = photo;
    } else {
      ava.classList.add("tc-ava-fallback");
    }
    ava.appendChild(img);
    ava.appendChild(el("span", "tc-initials", initialsOf(displayName)));
    hero.appendChild(ava);

    var head = el("div", "tc-head");
    head.appendChild(el("div", "tc-kicker", tr.kicker));
    var title = el("h2", "tc-name", displayName);
    title.id = "tc-name";
    head.appendChild(title);

    var badges = el("div", "tc-badges");
    var genders = splitList(team ? team.gender : current.fallback.gender);
    var categories = splitList(team ? team.category : current.fallback.category);
    var genres = team && Array.isArray(team.genres)
      ? team.genres
      : splitList(current.fallback.genres);
    var targets = team && team.target_type && team.target_type !== "idol"
      ? [team.target_type]
      : splitList(current.fallback.target);
    // 아티스트·밴드(アーティスト 표시 또는 category === 'artist')는 地下·지하 배지를 절대 띄우지 않는다.
    var catL = splitList(team ? team.category : current.fallback.category).map(function (x) { return String(x).toLowerCase(); });
    var isArtistTeam = !!(catL.indexOf("artist") >= 0 || catL.indexOf("band") >= 0 ||
      (team && ["artist", "band"].indexOf(String(team.target_type || "").toLowerCase()) >= 0) ||
      targets.some(function (x) { return x === "artist" || x === "band"; }));
    // 캐릭터(target_type === 'character')도 地下 배지를 띄우지 않는다.
    var hideUnderBadge = isArtistTeam ||
      !!(team && String(team.target_type || "").toLowerCase() === "character") ||
      targets.indexOf("character") >= 0;

    genders.forEach(function (g) {
      if (tr.genders[g]) addBadge(badges, tr.genders[g],
        g === "female" ? "tc-badge--female" : (g === "male" ? "tc-badge--male" : "tc-badge--mixed"));
    });
    categories.forEach(function (c) {
      if (hideUnderBadge && c === "underground") return;
      if (tr.categories[c]) addBadge(badges, tr.categories[c],
        c === "underground" ? "tc-badge--under" : "tc-badge--major");
    });
    // 🏆 그룹 팔로워 랭킹 배지 — 랭킹에 있는 팀만(일부 집계면 '일부' 표시), 탭하면 랭킹 페이지로.
    var teamRank = findTeamRank(team, name);
    if (teamRank) badges.appendChild(makeTeamRankBadge(teamRank, team, name, lang));
    genres.forEach(function (g) {
      var label = lang === "ja" ? g : (GENRE_KO[g] || g);
      addBadge(badges, label, "tc-badge--genre");
    });
    var hasTypeBadge = false;
    if (team && team.target_type && tr.types[team.target_type]) {
      addBadge(badges, tr.types[team.target_type], "tc-badge--type");
      hasTypeBadge = true;
    } else {
      targets.forEach(function (x) {
        if (x !== "idol" && tr.types[x]) {
          addBadge(badges, tr.types[x], "tc-badge--type");
          hasTypeBadge = true;
        }
      });
    }
    if (isArtistTeam && !hasTypeBadge) addBadge(badges, tr.types.artist, "tc-badge--type");
    if (badges.childNodes.length) head.appendChild(badges);
    hero.appendChild(head);
    badgesBox.appendChild(hero);
  }

  function appendAux(body, name) {
    var tr = t();
    var aux = el("div", "tc-aux");

    var xLink = el("a", "tc-aux-btn tc-x-search");
    xLink.href = "https://x.com/search?q=" + encodeURIComponent(name) + "&src=typed_query&f=live";
    xLink.target = "_blank";
    xLink.rel = "noopener noreferrer";
    xLink.appendChild(el("span", null, "𝕏"));
    xLink.appendChild(el("span", null, tr.xSearch));

    var report = el("a", "tc-aux-btn tc-report");
    report.href = submitFormUrl();
    report.target = "_blank";
    report.rel = "noopener noreferrer";
    report.appendChild(el("span", null, "💡"));
    report.appendChild(el("span", null, tr.report));

    aux.appendChild(xLink);
    aux.appendChild(report);
    body.appendChild(aux);
  }

  function renderLinks(body, team, skipKeys) {
    var tr = t();
    var links = (team && team.links && typeof team.links === "object") ? team.links : {};
    var skip = Array.isArray(skipKeys) ? skipKeys : [];
    var keys = LINK_ORDER.slice();
    Object.keys(links).forEach(function (k) {
      if (keys.indexOf(k) < 0) keys.push(k);
    });
    var box = el("div", "tc-links");
    var count = 0;
    keys.forEach(function (key) {
      if (skip.indexOf(key) >= 0) return;      // 공식 SNS 아이콘 버튼으로 이미 표시
      var url = safeUrl(links[key]);
      if (!url || !/^https?:\/\//i.test(url)) return;
      // 🧹 not_found 확정 죽은 팀 SNS 링크는 텍스트 버튼으로도 싣지 않는다(아이콘과 같은 규칙).
      if (isSnsNotFound("team", key, url)) return;
      var a = document.createElement("a");
      a.className = "tc-link tc-link--" + String(key).replace(/[^a-z0-9_-]/gi, "");
      a.href = url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      var label = (tr.links && tr.links[key]) || key;
      a.appendChild(el("span", null, label));
      a.appendChild(el("span", null, "↗"));
      box.appendChild(a);
      count += 1;
    });
    if (count) body.appendChild(box);
    return count;
  }

  function safeVideoId(v) { var s = String(v || ""); return /^[A-Za-z0-9_-]{6,20}$/.test(s) ? s : ""; }
  function safeYoutubeUrl(u) {
    var s = String(u || "");
    return /^https:\/\/www\.youtube\.com\/watch\?v=[A-Za-z0-9_-]+$/.test(s) ? s : "";
  }

  /* 🎬 대표곡 미리보기 — 처음엔 가벼운 썸네일 버튼만, 클릭했을 때만 youtube-nocookie iframe 을 붙인다. */
  function renderVideoSection(video, displayName) {
    var tr = t();
    var lang = getLang();
    var vid = safeVideoId(video && video.videoId);
    if (!vid) return null;
    var box = el("section", "tc-video");
    box.setAttribute("aria-label", tr.videoTitle);
    var kind = (tr.videoKinds && video.videoKind && tr.videoKinds[video.videoKind]) || "";

    var head = el("div", "tc-video-head");
    head.appendChild(el("h3", "tc-video-title", tr.videoTitle));
    if (kind) head.appendChild(el("span", "tc-video-kind", kind));
    box.appendChild(head);

    var stage = el("div", "tc-video-stage");
    if (current && current.videoOpen) {
      var frame = document.createElement("iframe");
      frame.className = "tc-video-frame";
      frame.src = YT_EMBED + vid + "?rel=0";
      frame.title = (lang === "ja" ? (video.title || displayName) : displayName) + " — " + tr.videoTitle;
      frame.setAttribute("allow", "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share");
      frame.setAttribute("allowfullscreen", "");
      frame.setAttribute("loading", "lazy");
      frame.setAttribute("referrerpolicy", "strict-origin-when-cross-origin");
      stage.appendChild(frame);
    } else {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "tc-video-thumb";
      btn.setAttribute("data-video-id", vid);
      btn.setAttribute("aria-label", tr.videoPlay + " — " + displayName);
      var img = document.createElement("img");
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.referrerPolicy = "no-referrer";
      img.src = "https://i.ytimg.com/vi/" + vid + "/hqdefault.jpg";
      img.addEventListener("error", function () { btn.classList.add("tc-video-fallback"); });
      btn.appendChild(img);
      btn.appendChild(el("span", "tc-video-play", "▶"));
      btn.addEventListener("click", function () {
        if (!current) return;
        current.videoOpen = true;
        renderModal();
      });
      stage.appendChild(btn);
    }
    box.appendChild(stage);

    // JA: 공식 영상 제목 그대로 · KO: 제목에 일본어가 섞이므로 팀 표시명과 영상 종류만 보여 준다.
    var caption = lang === "ja" ? String(video.title || "") : (displayName + (kind ? " · " + kind : ""));
    if (caption) box.appendChild(el("p", "tc-video-caption", caption));

    var link = safeYoutubeUrl(video.url);
    if (link) {
      var a = document.createElement("a");
      a.className = "tc-video-open";
      a.href = link;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = tr.videoOpen;
      box.appendChild(a);
    }
    box.appendChild(el("p", "tc-video-note", tr.videoNote));
    return box;
  }

  /* 📸 체키·특전회 요금 박스 — 공식 출처에서 확인된 항목만 미니 표로 보여 준다. 없으면 null(섹션 숨김). */
  function renderCheki(cheki, displayName) {
    if (!cheki || !cheki.entry || !Array.isArray(cheki.items) || !cheki.items.length) return null;
    var tr = t();
    var lang = getLang();
    var entry = cheki.entry;
    var src = String(entry.sourceUrl || "");
    if (!/^https:\/\//i.test(src)) return null;
    var box = el("section", "tc-cheki");
    box.setAttribute("aria-label", (tr.chekiAria && displayName) ? tr.chekiAria(displayName) : tr.chekiTitle);
    var head = el("div", "tc-cheki-head");
    head.appendChild(el("h3", "tc-cheki-title", tr.chekiTitle));
    box.appendChild(head);
    var list = el("ul", "tc-cheki-list");
    cheki.items.forEach(function (it) {
      var label = (lang === "ja" ? (it.labelJa || it.labelKo) : (it.labelKo || it.labelJa)) || "";
      var note = (lang === "ja" ? (it.noteJa || "") : (it.noteKo || "")) || "";
      if (!label) return;
      var row = el("li", "tc-cheki-row");
      var main = el("div", "tc-cheki-main");
      main.appendChild(el("span", "tc-cheki-label", label));
      if (note) main.appendChild(el("span", "tc-cheki-note", note));
      row.appendChild(main);
      var price = Number(it.priceJpy);
      row.appendChild(el("span", "tc-cheki-price", "¥" + price.toLocaleString("ja-JP")));
      list.appendChild(row);
    });
    if (!list.childNodes.length) return null;
    box.appendChild(list);
    var teamNote = (lang === "ja" ? (entry.noteJa || "") : (entry.noteKo || "")) || "";
    if (teamNote) box.appendChild(el("p", "tc-cheki-sub", teamNote));
    var foot = el("div", "tc-cheki-foot");
    var a = document.createElement("a");
    a.className = "tc-cheki-src";
    a.href = src;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = tr.chekiSource;
    foot.appendChild(a);
    foot.appendChild(el("span", "tc-cheki-meta", tr.chekiMeta));
    box.appendChild(foot);
    return box;
  }

  function membersView(members, lang) {
    var countLabel = function (n) { return lang === "ja" ? n + "人" : n + "명"; };
    if (Array.isArray(members)) {
      var names = members.map(function (x) { return String(x || "").trim(); }).filter(Boolean);
      if (!names.length) return null;
      return { count: countLabel(names.length), names: names };
    }
    if (typeof members === "number" && members > 0) {
      return { count: countLabel(members), names: [] };
    }
    if (typeof members === "string" && members.trim()) {
      return { count: members.trim(), names: [] };
    }
    return null;
  }

  /* memberProfiles: 멤버 사진·이름·개인 X 링크. 안전한 값만 통과시킨다.
   * 2026-12-30 세나님 지시 #114992 (초등학생 멤버 개인정보 보호): hidePhotosAndMemberX 팀이거나
   * 초등학생으로 제외 표시(excludeFromRanking·excludeFromPromotion)된 멤버는 사진·개인 X 링크를 싣지 않는다. */
  function memberProfilesView(team) {
    var list = (team && Array.isArray(team.memberProfiles)) ? team.memberProfiles : [];
    var hideAll = !!(team && team.hidePhotosAndMemberX === true);
    var out = [];
    list.forEach(function (m) {
      if (!m || typeof m !== "object") return;
      var name = String(m.name || "").trim();
      var nameKo = String(m.nameKo || "").trim();
      if (!name && !nameKo) return;
      var restricted = hideAll || m.excludeFromRanking === true || m.excludeFromPromotion === true;
      var x = String(m.xUrl || "").trim();
      var ig = String(m.instagramUrl || "").trim();
      var tt = String(m.tiktokUrl || "").trim();
      var sr = String(m.showroomUrl || "").trim();
      out.push({
        name: name,
        nameKo: nameKo,
        restricted: restricted,
        photo: restricted ? "" : safeUrl(m.photo),
        xUrl: restricted ? "" : (/^https:\/\/(?:www\.)?(?:x|twitter)\.com\//i.test(x) ? x : ""),
        instagramUrl: restricted ? "" : (/^https:\/\/(?:www\.)?instagram\.com\//i.test(ig) ? ig : ""),
        tiktokUrl: restricted ? "" : (/^https:\/\/(?:www\.)?tiktok\.com\//i.test(tt) ? tt : ""),
        showroomUrl: restricted ? "" : (/^https:\/\/(?:www\.)?showroom-live\.com\//i.test(sr) ? sr : "")
      });
    });
    return out;
  }

  /* 초등학생 멤버 보호 안내 문구(2026-12-30 #114992) — 데이터의 privacyNotice(ja/ko)를 우선 쓰고,
   * 없으면 초등학생 멤버(제외 플래그 · hidePhotosAndMemberX)가 1명 이상 있는 팀에만 기본 문구를 돌려준다. */
  function privacyNoticeText(team, lang) {
    if (!team || typeof team !== "object") return "";
    var n = team.privacyNotice;
    if (n && typeof n === "object") {
      var v = lang === "ja" ? (n.ja || n.ko || "") : (n.ko || n.ja || "");
      if (String(v).trim()) return String(v).trim();
    }
    var hasElementary = team.hidePhotosAndMemberX === true;
    if (!hasElementary && Array.isArray(team.memberProfiles)) {
      hasElementary = team.memberProfiles.some(function (m) {
        return !!(m && (m.excludeFromRanking === true || m.excludeFromPromotion === true));
      });
    }
    if (!hasElementary) return "";
    var tr = I18N[lang] || I18N.ko;
    return tr.privacyNotice || "";
  }

  /* ── 🧍 1인 팀 소개 정규화 (2026-12-31 세나님 #118239 · IMG_5566 ちっぽけほのか) ──
   * 자동 생성 소개가 1인 팀인데 「アイドルグループ。現在1人で活動中。」처럼 모순이면
   *  · JA: 「ソロアイドル」 (예: 「〇〇は△△を拠点に活動するソロアイドル。」)
   *  · KO: 「1인 솔로 아이돌」
   * 로 바꿔 보여준다. 데이터(data/)는 건드리지 않고 표시 시점에만 정규화한다. */
  function memberCountOf(team) {
    if (!team || typeof team !== "object") return null;
    if (Array.isArray(team.memberProfiles) && team.memberProfiles.length) return team.memberProfiles.length;
    if (Array.isArray(team.members) && team.members.length) return team.members.length;
    if (Array.isArray(team.membersKo) && team.membersKo.length) return team.membersKo.length;
    if (typeof team.members === "number" && team.members > 0) return team.members;
    return null;
  }

  /* ── ✂️ 문장부호 외톨이 줄바꿈 방지 (2027-01-01 · IMG_5626) ────────────────────────
   *  iOS Safari(WKWebView)는 WORD JOINER(U+2060)를 무시하므로, 앞 낱말 + 뒤따르는 문장부호
   *  (。 、 ！ ？ ! ? ） )) 를 <span class="nw">(white-space: nowrap)</span> 로 묶어
   *  구두점이 다음 줄 맨 앞에 혼자 떨어지지 않게 한다(예: `アイドルグループ。` 의 `。`).
   *  - 앞 낱말 경계: Intl.Segmenter(ja, word) 가 있으면 그 단어, 없으면 문장부호·공백 전까지의
   *    글자 뭉치에서 뒤쪽만(반각 24 단위 = 전각 12자 상당) 취한다 — 좁은 화면 가로 넘침 방지.
   *  - HTML 은 escHtml 로 이스케이프한다. */
  var JA_PUNCT_CHARS = "。、！？!?）)";
  var PUNCT_NOWRAP_MAX_UNITS = 24;
  function isJaPunct(ch) { return JA_PUNCT_CHARS.indexOf(ch) >= 0; }
  function punctUnits(text) {
    var n = 0;
    for (var i = 0; i < text.length; i++) {
      var o = text.charCodeAt(i);
      var wide = (o >= 0x1100 && o <= 0x115f) || (o >= 0x2e80 && o <= 0xa4cf) || (o >= 0xac00 && o <= 0xd7a3)
        || (o >= 0xf900 && o <= 0xfaff) || (o >= 0xfe30 && o <= 0xfe4f) || (o >= 0xff00 && o <= 0xff60)
        || (o >= 0xffe0 && o <= 0xffe6);
      n += wide ? 2 : 1;
    }
    return n;
  }
  function punctTailByUnits(text, maxUnits) {
    if (punctUnits(text) <= maxUnits) return text;
    var units = 0, i = text.length;
    while (i > 0) {
      var step = (i >= 2 && text.charCodeAt(i - 1) >= 0xdc00 && text.charCodeAt(i - 1) <= 0xdfff) ? 2 : 1;
      var add = punctUnits(text.slice(i - step, i));
      if (units + add > maxUnits) break;
      units += add; i -= step;
    }
    return text.slice(i);
  }
  function punctWordTokens(text) {
    if (typeof Intl !== "undefined" && Intl.Segmenter) {
      try {
        var seg = new Intl.Segmenter("ja", { granularity: "word" });
        var it = seg.segment(text)[Symbol.iterator](), list = [], r;
        while (!(r = it.next()).done) list.push(r.value.segment);
        if (list.length) return list;
      } catch (e) { /* fall through */ }
    }
    // 폴백: 공백·문장부호 전까지를 한 ‘낱말’ 뭉치로, 공백·문장부호는 따로 토큰으로
    var out = [], buf = "";
    for (var i = 0; i < text.length; i++) {
      var ch = text.charAt(i);
      if (/\s/.test(ch) || isJaPunct(ch)) {
        if (buf) { out.push(buf); buf = ""; }
        out.push(ch);
      } else { buf += ch; }
    }
    if (buf) out.push(buf);
    return out.filter(function (x) { return x; });
  }
  /* ── 🧩 단어 경계 줄바꿈 기회(<wbr>) — 2027-01-01 팀 소개 줄바꿈(글자 중간 끊김) 개선 ─────────
   * iOS Safari(WKWebView)는 word-break: auto-phrase 를 지원하지 않아 keep-all 폴백 상태에서
   * overflow-wrap: break-word 가 「アイドルグルー / プ」「ハイテンショ / ン元気」처럼 글자 중간을 끊는다.
   * 공통 해법: 같은 문자군(가타카나·한자·히라가나·영숫자)이 이어지는 곳은 끊지 않고,
   * 문자군이 바뀌는 낱말 경계에만 <wbr>(줄바꿈 기회)을 넣는다.
   *  · アイドルグループ · ハイテンション · 大阪府 · 活動中 처럼 같은 문자군 덩어리는 통째 유지
   *  · 닫는 문장부호 뒤(。|현재)는 허용, 여는 괄호 뒤·닫는 문장부호 앞·기호(☆ 등) 옆은 금지
   *  · 한국어·공백·영문 단어 사이는 기존 공백/keep-all 줄바꿈에 맡기고 건드리지 않는다 */
  function jaCharClass(ch) {
    if (!ch) return "";
    var o = ch.charCodeAt(0);
    if (o >= 0x3041 && o <= 0x3096) return "h";                       // 히라가나
    if ((o >= 0x30A1 && o <= 0x30FA) || (o >= 0x30FC && o <= 0x30FF)) return "k"; // 가타카나 · ー
    if ((o >= 0x3400 && o <= 0x4DBF) || (o >= 0x4E00 && o <= 0x9FFF) || ch === "々") return "c"; // 한자
    if ((o >= 0x30 && o <= 0x39) || (o >= 0xFF10 && o <= 0xFF19)) return "d";   // 숫자
    if ((o >= 0x41 && o <= 0x5A) || (o >= 0x61 && o <= 0x7A) || (o >= 0xFF21 && o <= 0xFF3A) || (o >= 0xFF41 && o <= 0xFF5A)) return "a"; // 영문
    if (/\s/.test(ch)) return "s";
    if ("。、！？!?）)」』】］]".indexOf(ch) >= 0) return "p";     // 닫는 문장부호
    if ("「（(『【［[{".indexOf(ch) >= 0) return "o";            // 여는 괄호
    return "x";                                                   // 기호(☆·♪ 등)
  }
  function jaWbrAllowed(prevText, nextText) {
    if (!prevText || !nextText) return false;
    var a = jaCharClass(prevText.charAt(prevText.length - 1));
    var b = jaCharClass(nextText.charAt(0));
    if (!a || !b) return false;
    if (a === "s" || b === "s" || a === "o" || b === "p" || a === "x" || b === "x") return false;
    if (a === b) return false;   // 같은 문자군(アイドルグループ · ハイテンション · 大阪府)은 통째 유지
    // 숫자와 일본어 문자가 붙은 곳(6人 · 2026年)은 끊지 않는다
    if ((a === "d" && (b === "h" || b === "k" || b === "c")) || (b === "d" && (a === "h" || a === "k" || a === "c"))) return false;
    return true;
  }
  /* 일반 텍스트 → [{text, wrap, wbrAfter}] 그룹. 문장부호 뭉침은 앞 낱말과 한 묶음(wrap=true). */
  function jaPunctGroups(text) {
    var s = String(text == null ? "" : text);
    if (!s) return [];
    var tokens = punctWordTokens(s);
    var groups = [];
    for (var i = 0; i < tokens.length; i++) {
      var tk = tokens[i];
      if (!tk) continue;
      if (isJaPunct(tk.charAt(0)) && groups.length && !/^\s+$/.test(groups[groups.length - 1])) {
        groups[groups.length - 1] += tk;   // 문장부호는 앞 낱말에 붙인다(공백 뒤는 제외)
      } else {
        groups.push(tk);
      }
    }
    var out = [];
    for (var g = 0; g < groups.length; g++) {
      var grp = groups[g];
      var last = grp.charAt(grp.length - 1);
      var startLen = out.length;
      // 낱말이 앞에 있고 문장부호로 끝나는 묶음만 nowrap — 단독 문장부호·공백은 그대로
      if (isJaPunct(last) && !isJaPunct(grp.charAt(0)) && !/^\s+$/.test(grp)) {
        var punctTail = "";
        for (var k = grp.length - 1; k >= 0 && isJaPunct(grp.charAt(k)); k--) punctTail = grp.charAt(k) + punctTail;
        var word = grp.slice(0, grp.length - punctTail.length);
        var keep = punctTail;
        var room = PUNCT_NOWRAP_MAX_UNITS - punctUnits(punctTail);
        if (room > 0) keep = punctTailByUnits(word, room) + punctTail;
        var cut = grp.length - keep.length;
        if (cut > 0) out.push({ text: grp.slice(0, cut), wrap: false });
        out.push({ text: keep, wrap: true });
      } else {
        out.push({ text: grp, wrap: false });
      }
      // 다음 묶음과의 사이가 낱말 경계이면 줄바꿈 기회(<wbr>)를 이 묶음 끝에 붙인다. (nw 로 쪼갠 묶음은 마지막 토막에만)
      if (g < groups.length - 1 && out.length > startLen && /[^。、！？!?）)]/.test(grp) && jaWbrAllowed(grp, groups[g + 1])) {
        out[out.length - 1].wbrAfter = true;
      }
    }
    return out;
  }
  /* 일반 텍스트 → 문장부호 보호 HTML(테스트·디버그용). 화면은 appendJaPunct 로 노드를 만든다. */
  function protectJaPunctHtml(text) {
    return jaPunctGroups(text).map(function (g) {
      var html = g.wrap ? '<span class="nw">' + escHtml(g.text) + "</span>" : escHtml(g.text);
      return g.wbrAfter ? html + "<wbr>" : html;
    }).join("");
  }
  /* 부모 노드에 문장부호 보호 토막을 붙인다 — <span class="nw"> + 일반 텍스트 노드 + 단어 경계 <wbr>. */
  function appendJaPunct(parent, text) {
    var groups = jaPunctGroups(text);
    for (var i = 0; i < groups.length; i++) {
      var grp = groups[i];
      if (!grp.text) continue;
      if (grp.wrap) parent.appendChild(el("span", "nw", grp.text));
      else if (typeof document.createTextNode === "function") parent.appendChild(document.createTextNode(grp.text));
      else parent.appendChild(el("span", null, grp.text));
      if (grp.wbrAfter) parent.appendChild(el("wbr"));
    }
    return parent;
  }
  function escHtml(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function soloBioText(bio, lang, team) {
    var text = String(bio || "");
    if (!text) return text;
    if (memberCountOf(team) !== 1) return text;
    if (lang === "ja") {
      if (text.indexOf("現在1人で活動中") !== -1) {
        text = text.replace(/現在1人で活動中。?/g, "").replace(/アイドルグループ/g, "ソロアイドル");
      } else if (text.indexOf("メンバー1人") !== -1) {
        text = text.replace(/メンバー1人。?/g, "").replace(/アイドルグループ。?/g, "ソロアイドル。");
      }
      text = text.replace(/1人組アイドルグループ/g, "ソロアイドル");
    } else {
      if (/1인\s*아이돌\s*그룹/.test(text) || (/아이돌\s*그룹/.test(text) && /(현재\s*)?멤버\s*1명/.test(text))) {
        text = text.replace(/1인\s*아이돌\s*그룹/g, "1인 솔로 아이돌").replace(/아이돌\s*그룹/g, "1인 솔로 아이돌");
        text = text.replace(/(^|[.。]\s*)(현재\s*)?멤버\s*1명[.。]?/g, "$1").replace(/\s+$/, "");
      }
    }
    return text;
  }

  /* 플랫폼별 팔로워·순위 행 하나 추가 — 수집된 값(>0)이 있고 순위가 있을 때만. */
  function addMemberRankRow(rows, rec, plat) {
    if (!rec) return;
    var raw = rec[plat];
    if (raw === null || raw === undefined || raw === "") return;
    var v = Number(raw);
    if (!isFinite(v) || v <= 0) return;
    var rank = memberSnsRankOf(rec, plat);
    if (rank === null || rank === undefined) return;
    rows.push({ plat: plat, value: v, rank: rank });
  }

  /* 📊 멤버 카드 플랫폼별 미니 배지 — X · IG · TT 를 한 플랫폼당 한 줄씩.
   *  예: X 57.4万 #3 / IG 107万 #1 / TT 82.6万 #4 (수집된 플랫폼만, 미수집은 생략).
   *  idol_member_sns.json 이 없거나 미수록이면 기존 X 랭킹 배지 하나로 폴백한다. */
  function memberRankBadges(m, team, display, lang, tr) {
    if (m.restricted) return null;   // 초등학생 보호(제외 플래그 · hidePhotosAndMemberX)는 배지도 싣지 않는다
    var rows = [];
    var rec = findMemberSnsRecord(m);
    if (rec) {
      var h = handleFromXUrl(m.xUrl);
      if (h && String(rec.handle || "").toLowerCase() === h) addMemberRankRow(rows, rec, "x");
      // 2027-01-02 세나님 IMG_5671·5672 — memberProfiles 에 instagramUrl/tiktokUrl 이 빠져 있어도
      // idol_member_sns.json 레코드의 실측값(IG · TT >0)이 있으면 배지에 반드시 싣는다.
      // (예: W.ダブルヴィー らん(@w_ran__) — memberProfiles 엔 xUrl 만 있지만 TT 125,900 실측)
      addMemberRankRow(rows, rec, "instagram");
      addMemberRankRow(rows, rec, "tiktok");
    }
    if (!rows.length) {
      var mr = findMemberRank(m, team, team && team.name);
      if (mr && mr.rank && mr.followers !== null && mr.followers !== undefined) {
        rows.push({ plat: "x", value: mr.followers, rank: mr.rank, fallback: true });
      }
    }
    if (!rows.length) return null;
    var box = el("div", "tc-mp-ranks");
    box.setAttribute("data-sns-ranks", "1");
    rows.forEach(function (r) {
      var short = r.plat === "instagram" ? "ig" : (r.plat === "tiktok" ? "tt" : "x");
      var cls = "tc-mp-rank tc-mp-rank--" + short + (r.plat === "x" ? " tc-mp-followers" : "");
      var pill = el("span", cls);
      pill.setAttribute("data-plat", r.plat);
      pill.setAttribute("data-rank", String(r.rank));
      var label = MEMBER_SNS_SHORT[r.plat] || "X";
      var exact = exactFollowers(r.value);
      pill.setAttribute("aria-label", r.fallback
        ? tr.rankMemberAria(display, r.rank, exact)
        : tr.rankMemberPlatAria(display, label, exact, r.rank));
      pill.appendChild(el("span", "tc-mp-rank-plat", label));
      pill.appendChild(el("span", r.plat === "x" ? "tc-mp-followers-n" : "tc-mp-rank-n", compactFollowers(r.value, lang)));
      pill.appendChild(el("span", r.plat === "x" ? "tc-mp-followers-r" : "tc-mp-rank-r", "#" + r.rank));
      box.appendChild(pill);
    });
    return box;
  }

  /* 🔗 멤버 개인 SNS 아이콘 버튼 — memberProfiles 의 xUrl · instagramUrl · tiktokUrl 중 있는 것만
   * 같은 크기의 작은 아이콘 버튼으로 한 줄(flex-wrap: nowrap · gap 4px)에 나란히 싣는다.
   * 2027-01-02 세나님 IMG_5671·5672 — memberProfiles 에 URL 이 빠졌어도 idol_member_sns.json 레코드에
   * 실측값(>0)과 공식 URL 이 있으면 그 링크를 아이콘으로 싣는다(있을 때만 · 형식 검증 후).
   * 초등학생 보호(hidePhotosAndMemberX · 제외 멤버)는 memberProfilesView 가 링크를 비워 숨긴다. */
  function memberSnsIconRow(m, display, tr) {
    if (m.restricted) return null;
    var rec = findMemberSnsRecord(m);
    function recordUrl(plat) {
      if (!rec) return "";
      var v = Number(rec[plat]);
      if (!isFinite(v) || v <= 0) return "";
      var u = String(rec[plat + "Url"] || "").trim();
      if (plat === "instagram") return /^https:\/\/(?:www\.)?instagram\.com\//i.test(u) ? u : "";
      if (plat === "tiktok") return /^https:\/\/(?:www\.)?tiktok\.com\//i.test(u) ? u : "";
      return "";
    }
    var defs = [
      { key: "x", label: "X", url: m.xUrl, cls: "tc-mp-x tc-mp-sns tc-mp-sns--x" },
      { key: "instagram", label: "Instagram", url: m.instagramUrl || recordUrl("instagram"), cls: "tc-mp-sns tc-mp-sns--instagram" },
      { key: "tiktok", label: "TikTok", url: m.tiktokUrl || recordUrl("tiktok"), cls: "tc-mp-sns tc-mp-sns--tiktok" }
    ];
    var box = null;
    defs.forEach(function (d) {
      if (!d.url) return;
      // 🧹 not_found 확정 죽은 링크(예: 海月らな IG)는 멤버 카드 아이콘을 숨긴다(pending/private 는 유지).
      if (isSnsNotFound("member", d.key, d.url)) return;
      if (!box) {
        box = el("div", "tc-mp-sns-row");
        box.setAttribute("data-member-sns", "1");
      }
      var a = document.createElement("a");
      a.className = d.cls;
      a.href = d.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.setAttribute("data-sns", d.key);
      a.setAttribute("aria-label", tr.memberSnsAria(display, d.label));
      a.setAttribute("title", d.label);
      // 🎵 TikTok 은 흰 바탕에서도 또렷한 진한 검정 음표 아이콘(MEMBER_TIKTOK_ICON_SVG)을 쓴다.
      a.innerHTML = d.key === "tiktok" ? MEMBER_TIKTOK_ICON_SVG : (SNS_ICON_SVG[d.key] || "");
      box.appendChild(a);
    });
    return box;
  }

  /* ── 🧍 1인 솔로 본인 팀 판정 (2027-01-01 · IMG_5640 松山あおい) ─────────────────────
   * memberProfiles 가 1명이고 그 멤버 이름이 팀명과 같은 팀(예: 松山あおい · 折原伊桜).
   * 이런 팀은 헤더(프사 · 이름)와 「👥 メンバー 1人」 박스가 같은 사람을 두 번 그린다.
   * 박스는 접고, 헤더에 없는 정보(멤버 순위 뱃지 · 팀 아이콘에 없는 개인 SNS 링크)만 남긴다. */
  function soloSelfMember(team, list) {
    if (!team || !list || list.length !== 1) return null;
    if (team.memberCount !== undefined && team.memberCount !== null && team.memberCount !== 1) return null;
    var m = list[0];
    var tn = normName(team.name);
    var mn = normName(m.name);
    if (tn && mn && tn === mn) return m;
    if (!mn) {
      var tko = normName(team.nameKo);
      var mko = normName(m.nameKo);
      if (tko && mko && tko === mko) return m;
    }
    return null;
  }

  /* SNS URL 비교용 키 — 프로토콜 · www · 쿼리 · 끝 슬래시 차이를 무시한다. */
  function snsUrlKey(url) {
    return String(url || "").trim().toLowerCase()
      .replace(/^https?:\/\//, "").replace(/^www\./, "")
      .replace(/[?#].*$/, "").replace(/\/+$/, "");
  }

  /* 1인 솔로 본인 팀의 「👥 メンバー 1人」 박스 대체 — 헤더에 없는 것만 작게 남긴다.
   *  · 멤버 순위 뱃지(X · IG · TT): 있으면 그대로
   *  · 멤버 개인 SNS 링크: 팀 공식 SNS 아이콘 줄에 이미 같은 주소가 있으면 반복하지 않고,
   *    팀 아이콘에 없는 링크만 아이콘으로 남긴다(정보 손실 0).
   *  남길 것이 하나도 없으면 null → 박스 자체를 그리지 않는다. */
  function soloSelfExtra(team, m, lang, tr) {
    var display = lang === "ja" ? (m.name || m.nameKo) : (m.nameKo || m.name);
    var box = el("div", "tc-solo-extra");
    box.setAttribute("data-solo-self", "1");
    var ranks = memberRankBadges(m, team, display, lang, tr);
    if (ranks) box.appendChild(ranks);
    var snsRow = memberSnsIconRow(m, display, tr);
    if (snsRow && snsRow.childNodes && snsRow.childNodes.length) {
      var seen = {};
      snsLinksFor(team && team.name, team).forEach(function (it) { seen[snsUrlKey(it.url)] = 1; });
      var keep = [];
      for (var i = 0; i < snsRow.childNodes.length; i++) {
        var a = snsRow.childNodes[i];
        var href = "";
        if (a && typeof a.getAttribute === "function") href = a.getAttribute("href") || "";
        if (!href && a && a.href) href = a.href;
        if (href && !seen[snsUrlKey(href)]) keep.push(a);
      }
      if (keep.length) {
        var row = el("div", "tc-mp-sns-row");
        row.setAttribute("data-member-sns", "1");
        keep.forEach(function (a) { row.appendChild(a); });
        box.appendChild(row);
      }
    }
    return (box.childNodes && box.childNodes.length) ? box : null;
  }

  /* ── 📊 팀 모달 멤버 정렬 (2027-01-02 세나님 #126910 "팀안에서도 에스엔에스 숫자 합이 제일 많은 숫자 순으로 앞에 세워줘") ──
   * 팀 모달 「メンバー」 그리드의 표시 순서만 SNS 팔로워 합계(수집된 X + IG + TT 실측합) 내림차순으로 그린다.
   * 데이터(memberProfiles) 원본 배열 순서는 바꾸지 않는다.
   *  · 합계 = memberRankBadges 가 보여 주는 값과 같은 규칙: idol_member_sns.json 레코드에서
   *    X(핸들 일치 시) · IG · TT 의 실측값(>0) 합 — 2027-01-02 세나님 IMG_5671·5672 로
   *    memberProfiles 의 instagramUrl/tiktokUrl 유무에 의존하지 않는다(레코드 실측값이 있으면 합산).
   *    레코드가 없으면 X 랭킹(idol_member_followers.json) followers 로 폴백.
   *  · 숫자가 하나도 없는 멤버(미수집 · 초등학생 보호)는 뒤로 보내고, 동률 · 미수집끼리는
   *    기존 공식 순서를 그대로 둔다(안정 정렬 · 전부 미수집인 팀은 순서 변화 없음). */
  function memberSnsTotal(m, team) {
    if (!m || m.restricted) return null;
    var rec = findMemberSnsRecord(m);
    var sum = 0, any = false;
    if (rec) {
      var h = handleFromXUrl(m.xUrl);
      if (h && String(rec.handle || "").toLowerCase() === h) {
        var xv = Number(rec.x);
        if (isFinite(xv) && xv > 0) { sum += xv; any = true; }
      }
      // memberProfiles 에 SNS URL 이 없어도 레코드의 IG · TT 실측값(>0)을 합계에 반영한다.
      var iv = Number(rec.instagram);
      if (isFinite(iv) && iv > 0) { sum += iv; any = true; }
      var tv = Number(rec.tiktok);
      if (isFinite(tv) && tv > 0) { sum += tv; any = true; }
    }
    if (any) return sum;
    var mr = findMemberRank(m, team, team && team.name);
    if (mr && mr.followers !== null && mr.followers !== undefined) {
      var fv = Number(mr.followers);
      if (isFinite(fv) && fv > 0) return fv;
    }
    return null;
  }

  /* X 팔로워·랭킹 폴백 키 — SNS 합계가 동률이거나 미실측일 때의 차선 기준. */
  function memberXFallbackKey(m, team) {
    if (!m || m.restricted) return null;
    var mr = findMemberRank(m, team, team && team.name);
    if (!mr) return null;
    var f = Number(mr.followers), r = Number(mr.rank);
    var hasF = mr.followers !== null && mr.followers !== undefined && isFinite(f) && f > 0;
    var hasR = mr.rank !== null && mr.rank !== undefined && isFinite(r) && r > 0;
    if (!hasF && !hasR) return null;
    return { followers: hasF ? f : -1, rank: hasR ? r : 9007199254740991 };
  }

  function sortMemberProfilesBySns(list, team) {
    var rows = (Array.isArray(list) ? list : []).map(function (m, i) {
      return { m: m, i: i, total: memberSnsTotal(m, team), x: memberXFallbackKey(m, team) };
    });
    rows.sort(function (a, b) {
      var an = a.total === null, bn = b.total === null;
      if (an !== bn) return an ? 1 : -1;
      if (!an && b.total !== a.total) return b.total - a.total;
      // 동률·미실측: X 팔로워 많은 순 → 랭킹(작은 순) → 원래 공식 순서
      if (a.x && b.x) {
        if (b.x.followers !== a.x.followers) return b.x.followers - a.x.followers;
        if (a.x.rank !== b.x.rank) return a.x.rank - b.x.rank;
      } else if (a.x) return -1;
      else if (b.x) return 1;
      return a.i - b.i;
    });
    return rows.map(function (r) { return r.m; });
  }

  function renderMemberProfiles(team, lang) {
    var list = memberProfilesView(team);
    if (!list.length) return null;
    var tr = I18N[lang] || I18N.ko;
    // 🧍 1인 · 멤버명 == 팀명(솔로 본인 팀): 헤더와 똑같은 사진·이름의 「メンバー 1人」 박스를 반복하지 않는다.
    var soloSelf = soloSelfMember(team, list);
    if (soloSelf) return soloSelfExtra(team, soloSelf, lang, tr);
    // 📊 표시 순서 = SNS 팔로워 합계 내림차순(미수집은 뒤 · 동률은 기존 공식 순서).
    list = sortMemberProfilesBySns(list, team);
    var box = el("section", "tc-member-profiles");
    box.setAttribute("aria-label", tr.memberSection);
    var head = el("div", "tc-mp-head");
    head.appendChild(el("h3", "tc-mp-title", tr.memberSection));
    head.appendChild(el("span", "tc-mp-count", tr.count(list.length)));
    box.appendChild(head);
    var grid = el("div", "tc-mp-grid");
    // 2026-12-31 세나님 #118216 — 1~2명 팀 가운데 정렬용 인원 수(data-count). 3명 이상은 3열 그대로.
    grid.setAttribute("data-count", String(list.length));
    list.forEach(function (m) {
      var display = lang === "ja" ? (m.name || m.nameKo) : (m.nameKo || m.name);
      var item = el("div", "tc-mp-item");
      var ava = el("div", "tc-mp-ava");
      var img = document.createElement("img");
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      if (m.photo) {
        if (/^https?:\/\//i.test(m.photo)) img.referrerPolicy = "no-referrer";
        img.addEventListener("error", function () { ava.classList.add("tc-mp-fallback"); });
        img.src = m.photo;
      } else {
        ava.classList.add("tc-mp-fallback");
      }
      ava.appendChild(img);
      ava.appendChild(el("span", "tc-mp-initials", initialsOf(display)));
      item.appendChild(ava);
      item.appendChild(el("div", "tc-mp-name", display));
      // 📊 플랫폼별 팔로워·순위 미니 배지 (2026-12-31 #118458) — X · IG · TT 한 플랫폼당 한 줄.
      //    수집된 플랫폼만 표시하고, 동률은 표준 경쟁 순위(공동 순위 · 다음 순위 건너뜀)다.
      var ranks = memberRankBadges(m, team, display, lang, tr);
      if (ranks) item.appendChild(ranks);
      // 🔗 개인 SNS 아이콘 버튼 (X · Instagram · TikTok) — 보유한 플랫폼만 한 줄에 나란히.
      //    X 랭킹에 미수록이어도 링크가 있으면 아이콘은 그대로 보인다.
      var snsRow = memberSnsIconRow(m, display, tr);
      if (snsRow) item.appendChild(snsRow);
      grid.appendChild(item);
    });
    box.appendChild(grid);
    return box;
  }

  /* ── 단독 공연(출연 1팀) 카드: 출연 칩 바로 아래에 멤버 사진·이름·개인 𝕏 를 클릭 없이 노출 ──
   *  - 출연 팀이 정확히 1팀(team-link 1개)이고 그 팀이 idol_teams_web.json 의 memberProfiles 를 가질 때만.
   *  - 2팀 이상(합동·서킷·대반)이나 memberProfiles 가 없는 팀은 아무 영역도 만들지 않는다.
   *  - 상세(상세 · 팁)를 열 때 idol_teams_web.json 을 1회 lazy fetch(cache: no-cache)해 붙인다.
   *  - 멤버 순서는 모달과 같은 sortMemberProfilesBySns 기준(SNS 합계 내림차순 · 동률/미실측은 X 팔로워·랭킹순). */
  function soloChips(row) {
    if (!row || typeof row.querySelectorAll !== "function") return [];
    var list = row.querySelectorAll(".act-chip.team-link[data-team]");
    return list ? Array.prototype.slice.call(list) : [];
  }

  function soloTeamName(row) {
    var chips = soloChips(row);
    if (chips.length !== 1) return "";
    var chip = chips[0];
    return String((chip && chip.getAttribute ? chip.getAttribute("data-team") : "") || "").trim();
  }

  function soloLineupRow(card) {
    if (!card || typeof card.querySelectorAll !== "function") return null;
    var rows = card.querySelectorAll(".event-info .ei-row");
    for (var i = 0; i < (rows ? rows.length : 0); i++) {
      var row = rows[i];
      var key = row && row.querySelector ? row.querySelector(".ei-key") : null;
      if (!key) continue;
      var k = (key.getAttribute && (key.getAttribute("data-ko") || key.getAttribute("data-ja"))) || key.textContent || "";
      k = String(k).trim();
      if (k === "출연" || k === "出演") return row;
    }
    return null;
  }

  function buildSoloMemberBlock(team) {
    var list = memberProfilesView(team);
    if (!list.length) return null;
    // 📊 이벤트 카드 안 멤버 미리보기도 모달과 같은 순서 — SNS 합계(X+IG+TT) 내림차순
    //    (동률·미실측은 X 팔로워·랭킹순 → 원래 공식 순서).
    list = sortMemberProfilesBySns(list, team);
    var lang = getLang();
    var tr = I18N[lang] || I18N.ko;
    var box = el("div", "solo-members");
    box.setAttribute("role", "list");
    box.setAttribute("aria-label", tr.memberSection);
    box.setAttribute("data-team", (team && team.name) || "");
    var grid = el("div", "solo-members-grid");
    list.forEach(function (m) {
      var display = lang === "ja" ? (m.name || m.nameKo) : (m.nameKo || m.name);
      var item = el("div", "solo-member");
      item.setAttribute("role", "listitem");
      // 🏆 랭킹 데이터가 나중에 도착해도 멤버를 다시 찾을 수 있게 이름·X 주소를 남긴다.
      item.setAttribute("data-m-name", m.name || "");
      item.setAttribute("data-m-ko", m.nameKo || "");
      item.setAttribute("data-m-x", m.xUrl || "");
      item.setAttribute("data-team", (team && team.name) || "");
      var ava = el("span", "solo-member-ava");
      var img = document.createElement("img");
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      if (m.photo) {
        if (/^https?:\/\//i.test(m.photo)) img.referrerPolicy = "no-referrer";
        img.addEventListener("error", function () { ava.classList.add("solo-fallback"); });
        img.src = m.photo;
      } else {
        ava.classList.add("solo-fallback");
      }
      ava.appendChild(img);
      ava.appendChild(el("span", "solo-member-initials", initialsOf(display)));
      item.appendChild(ava);
      var nm = el("span", "solo-member-name", display);
      nm.setAttribute("data-ko", m.nameKo || m.name);
      nm.setAttribute("data-ja", m.name || m.nameKo);
      item.appendChild(nm);
      // 🏆 멤버 팔로워·전체 순위 배지 — 랭킹이 이미 로드돼 있으면 바로(없으면 숨김, 0 표시 금지).
      var mr = findMemberRank(m, team, team && team.name);
      if (mr) {
        item.setAttribute("data-solo-followers", "1");
        item.appendChild(makeSoloMemberFollowerBadge(mr, display, lang));
      }
      if (m.xUrl) {
        var a = document.createElement("a");
        a.className = "solo-member-x";
        a.href = m.xUrl;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.setAttribute("data-x-ko", (m.nameKo || m.name) + " " + I18N.ko.memberX);
        a.setAttribute("data-x-ja", (m.name || m.nameKo) + " " + I18N.ja.memberX);
        a.setAttribute("aria-label", lang === "ja" ? a.getAttribute("data-x-ja") : a.getAttribute("data-x-ko"));
        a.appendChild(el("span", null, "𝕏"));
        item.appendChild(a);
      }
      grid.appendChild(item);
    });
    box.appendChild(grid);
    return box;
  }

  /* 출연 1팀 카드에 멤버 블록을 붙인다. 이미 처리했거나 2팀 이상·memberProfiles 없음이면 아무것도 만들지 않는다. */
  function applySoloMemberBlock(card, lookup) {
    var row = soloLineupRow(card);
    if (!row) return false;
    if (row.getAttribute && row.getAttribute("data-solo-members")) return false;
    var name = soloTeamName(row);
    if (!name) return false;
    var team = null;
    if (typeof lookup === "function") team = lookup(name);
    else if (teamMap) team = teamMap.get(normName(name)) || null;
    if (!team) return false;
    row.setAttribute("data-solo-members", "1");
    var block = buildSoloMemberBlock(team);
    if (!block) return false;                        // 1팀이지만 memberProfiles 없음 → 그룹명 칩만 유지
    var val = (row.querySelector && row.querySelector(".ei-val")) || row;
    if (val && typeof val.appendChild === "function") val.appendChild(block);
    return true;
  }

  /* 🏆 단독 공연 카드용 랭킹·팔로워 배지 — 팀 카드 모달(tc-badge--rank · tc-mp-followers)과 같은
   *    data/idol_member_followers.json 을 쓴다. 데이터가 없으면 아무 배지도 만들지 않는다. */
  function soloTeamFor(name, lookup) {
    var team = null;
    if (typeof lookup === "function") team = lookup(name);
    if (!team && teamMap) team = teamMap.get(normName(name)) || null;
    return team;
  }

  /* 공연 카드 안 「팀 정보」/「チーム情報」 줄 — 없으면 null. */
  function soloInfoRow(card) {
    if (!card || typeof card.querySelectorAll !== "function") return null;
    var rows = card.querySelectorAll(".event-info .ei-row");
    for (var i = 0; i < (rows ? rows.length : 0); i++) {
      var row = rows[i];
      var key = row && row.querySelector ? row.querySelector(".ei-key") : null;
      if (!key) continue;
      var k = (key.getAttribute && (key.getAttribute("data-ko") || key.getAttribute("data-ja"))) || key.textContent || "";
      k = String(k).trim();
      if (k === "팀 정보" || k === "チーム情報") return row;
    }
    return null;
  }

  /* 팀 랭킹 배지(🏆 #122 · 8.2万) — 탭하면 랭킹 페이지의 해당 그룹 필터로 이동(KO/JA 분기). */
  function makeSoloRankBadge(teamRank, team, teamName, lang) {
    var tr = I18N[lang] || I18N.ko;
    var teamKey = teamRank.teamKey || normName(teamRank.name || teamName);
    var nameJa = teamRank.name || (team && team.name) || teamName;
    var nameKo = (team && team.nameKo) || nameJa;
    var display = lang === "ja" ? nameJa : nameKo;
    var a = el("a", "solo-rank-badge");
    a.href = "ranking.html?team=" + encodeURIComponent(teamKey) + (lang === "ja" ? "&lang=ja" : "");
    a.setAttribute("data-rank-team", teamKey);
    a.setAttribute("data-rank", String(teamRank.rank));
    a.setAttribute("data-followers-sum", String(teamRank.followersSum));
    a.setAttribute("data-name-ko", nameKo);
    a.setAttribute("data-name-ja", nameJa);
    a.setAttribute("aria-label", tr.rankTeamAria(display, teamRank.rank));
    a.appendChild(el("span", "solo-rank-icon", "🏆"));
    a.appendChild(el("span", "solo-rank-text", "#" + teamRank.rank + " · " + compactFollowers(teamRank.followersSum, lang)));
    if (teamRank.partial) a.appendChild(el("span", "solo-rank-partial", tr.rankPartial));
    return a;
  }

  /* 멤버 팔로워·전체 순위 배지(2.4万 #430) — 멤버 이름 아래·𝕏 버튼 위. */
  function makeSoloMemberFollowerBadge(mr, display, lang) {
    var tr = I18N[lang] || I18N.ko;
    var nameJa = mr.name || mr.nameKo || display;
    var nameKo = mr.nameKo || mr.name || display;
    var fb = el("span", "solo-member-followers");
    fb.setAttribute("data-rank", String(mr.rank));
    fb.setAttribute("data-followers", String(mr.followers));
    fb.setAttribute("data-name-ko", nameKo);
    fb.setAttribute("data-name-ja", nameJa);
    fb.setAttribute("aria-label", tr.rankMemberAria(display, mr.rank, exactFollowers(mr.followers)));
    fb.appendChild(el("span", "solo-member-followers-n", compactFollowers(mr.followers, lang)));
    fb.appendChild(el("span", "solo-member-followers-r", "#" + mr.rank));
    return fb;
  }

  /* 언어 전환 — 배지 숫자 표기(万/만)·링크(&lang=ja)·aria-label 을 맞춘다. */
  function syncSoloRankBadge(a, lang) {
    if (!a) return;
    var tr = I18N[lang] || I18N.ko;
    var sum = a.getAttribute("data-followers-sum");
    var rank = a.getAttribute("data-rank") || "";
    var teamKey = a.getAttribute("data-rank-team") || "";
    var nameJa = a.getAttribute("data-name-ja") || "";
    var nameKo = a.getAttribute("data-name-ko") || nameJa;
    var display = lang === "ja" ? nameJa : nameKo;
    if (teamKey) a.href = "ranking.html?team=" + encodeURIComponent(teamKey) + (lang === "ja" ? "&lang=ja" : "");
    if (rank && sum !== null && sum !== undefined && sum !== "") {
      var txt = (typeof a.querySelector === "function") ? a.querySelector(".solo-rank-text") : null;
      if (txt) txt.textContent = "#" + rank + " · " + compactFollowers(sum, lang);
      a.setAttribute("aria-label", tr.rankTeamAria(display, rank));
    }
  }

  function syncSoloMemberBadge(fb, lang) {
    if (!fb) return;
    var tr = I18N[lang] || I18N.ko;
    var followers = fb.getAttribute("data-followers");
    var rank = fb.getAttribute("data-rank") || "";
    var nameJa = fb.getAttribute("data-name-ja") || "";
    var nameKo = fb.getAttribute("data-name-ko") || nameJa;
    var display = lang === "ja" ? nameJa : nameKo;
    if (followers === null || followers === undefined || followers === "") return;
    var n = (typeof fb.querySelector === "function") ? fb.querySelector(".solo-member-followers-n") : null;
    if (n) n.textContent = compactFollowers(followers, lang);
    if (rank) fb.setAttribute("aria-label", tr.rankMemberAria(display, rank, exactFollowers(followers)));
  }

  /* 단독 출연 카드에 🏆 팀 랭킹 배지를 붙인다(「팀 정보」 줄 → 없으면 출연 줄). 랭킹에 없는 팀은 숨김. */
  function applySoloRankBadge(card, lookup) {
    if (!followerTeamMap) return false;
    var row = soloLineupRow(card);
    if (!row) return false;
    var name = soloTeamName(row);
    if (!name) return false;
    var team = soloTeamFor(name, lookup);
    var teamRank = findTeamRank(team, name);
    if (!teamRank) return false;
    var lang = getLang();
    var infoHost = soloInfoRow(card);
    var infoVal = (infoHost && infoHost.querySelector) ? infoHost.querySelector(".ei-val") : null;
    var lineVal = (row.querySelector && row.querySelector(".ei-val")) || null;
    var val = infoVal || lineVal || row;
    if (!val || typeof val.appendChild !== "function") return false;
    var existing = (typeof val.querySelector === "function") ? val.querySelector(".solo-rank-badge") : null;
    if (val.getAttribute && val.getAttribute("data-solo-rank") === "1") {
      if (existing) syncSoloRankBadge(existing, lang);
      return false;
    }
    var badge = makeSoloRankBadge(teamRank, team, name, lang);
    if (val.setAttribute) val.setAttribute("data-solo-rank", "1");
    if (!infoVal && typeof val.insertBefore === "function") {
      var members = (typeof val.querySelector === "function") ? val.querySelector(".solo-members") : null;
      if (members) { val.insertBefore(badge, members); return true; }
    }
    val.appendChild(badge);
    return true;
  }

  /* 단독 출연 카드의 멤버 칸마다 팔로워·순위 배지를 붙인다. 팔로워가 확인되지 않은 멤버는 숨김. */
  function applySoloFollowerBadges(card, lookup) {
    if (!followerMemberByHandle) return 0;
    if (!card || typeof card.querySelectorAll !== "function") return 0;
    var row = soloLineupRow(card);
    var rowTeam = row ? soloTeamName(row) : "";
    var items = card.querySelectorAll(".solo-member");
    var lang = getLang();
    var added = 0;
    for (var i = 0; i < (items ? items.length : 0); i++) {
      var item = items[i];
      if (!item || typeof item.getAttribute !== "function") continue;
      var teamName = item.getAttribute("data-team") || rowTeam;
      var team = soloTeamFor(teamName, lookup);
      var m = {
        name: item.getAttribute("data-m-name") || "",
        nameKo: item.getAttribute("data-m-ko") || "",
        xUrl: item.getAttribute("data-m-x") || ""
      };
      var mr = findMemberRank(m, team || { name: teamName }, teamName);
      if (!mr) continue;                       // 데이터 없는 멤버는 배지 없음(0 표시 금지)
      if (item.getAttribute("data-solo-followers") === "1") {
        var prev = (typeof item.querySelector === "function") ? item.querySelector(".solo-member-followers") : null;
        if (prev) syncSoloMemberBadge(prev, lang);
        continue;
      }
      var display = lang === "ja" ? (mr.name || mr.nameKo || m.name) : (mr.nameKo || mr.name || m.nameKo);
      var fb = makeSoloMemberFollowerBadge(mr, display, lang);
      item.setAttribute("data-solo-followers", "1");
      var xBtn = (typeof item.querySelector === "function") ? item.querySelector(".solo-member-x") : null;
      if (xBtn && typeof item.insertBefore === "function") item.insertBefore(fb, xBtn);
      else if (typeof item.appendChild === "function") item.appendChild(fb);
      added++;
    }
    return added;
  }

  function refreshSoloRankBadges() {
    if (!document.querySelectorAll) return;
    var lang = getLang();
    Array.prototype.forEach.call(document.querySelectorAll(".solo-rank-badge[data-rank-team]"), function (a) { syncSoloRankBadge(a, lang); });
    Array.prototype.forEach.call(document.querySelectorAll(".solo-member-followers[data-followers]"), function (fb) { syncSoloMemberBadge(fb, lang); });
  }

  /* ── 🏷 출연 칩(.act-chip.team-link) 구분 순위 배지 + X 팔로워 합계순 정렬 ─────────────────────
   *  - 배지: 地下 #158 / メジャー #12 (KO: 지하 #158 / 메이저 #12). data/idol_member_followers.json
   *    teams[]{tier, tierRank, rank, followersSum} 를 그대로 쓴다 = ranking.html 의 구분 순위.
   *    excludeFromRanking·tierRank 없음·랭킹 미수집 팀은 배지를 붙이지 않는다(빈 — 금지).
   *  - 정렬: 팔로워 합계(followersSum)가 있는 팀이 앞, 내림차순(전체 rank 오름차순) → 동률 rank →
   *    원래 DOM 순서. 메이저/지하 구분 없이 순수 숫자만 본다(지하가 메이저보다 많으면 지하가 앞).
   *    숫자가 없는 팀은 뒤쪽에 원래 DOM 순서 그대로(안정 정렬).
   *  - 정렬은 기존 칩 노드를 슬롯 자리에 insertBefore 로 옮길 뿐(복제·재바인딩 없음) — 문서 위임 클릭
   *    (팀 프로필 모달)은 그대로 동작한다. 랭킹 데이터는 출연 칩을 펼쳐 볼 때 1회 lazy fetch. */
  function chipTeamName(chip) {
    if (!chip || typeof chip.getAttribute !== "function") return "";
    return chip.getAttribute("data-team") || chip.getAttribute("data-ja") || chip.getAttribute("data-ko") || "";
  }

  /* data-team 이름 → { tier, tierRank, rank, followersSum }. 랭킹에 없거나 제외된 팀은 null. */
  function chipRankInfo(name) {
    if (!followerTeamMap) return null;
    var key = normName(name);
    if (!key) return null;
    var rec = followerTeamMap.get(key);
    if (!rec || rec.excludeFromRanking === true) return null;
    var sum = rec.followersSum;
    if (sum === null || sum === undefined || sum === "") sum = rec.totalFollowers;
    if (sum === null || sum === undefined || sum === "") sum = rec.followers;
    var hasSum = sum !== null && sum !== undefined && sum !== "" && isFinite(Number(sum));
    var tier = (rec.tier === "major" || rec.tier === "underground") ? rec.tier
      : ((rec.category === "major" || rec.category === "underground") ? rec.category : "");
    var tr = rec.tierRank;
    var hasTierRank = tier !== "" && tr !== null && tr !== undefined && tr !== ""
      && isFinite(Number(tr)) && Number(tr) > 0;
    var rk = rec.rank;
    var hasRank = rk !== null && rk !== undefined && rk !== "" && isFinite(Number(rk)) && Number(rk) > 0;
    return {
      tier: hasTierRank ? tier : "",
      tierRank: hasTierRank ? Math.round(Number(tr)) : null,
      rank: hasRank ? Math.round(Number(rk)) : null,
      followersSum: hasSum ? Number(sum) : null
    };
  }

  /* 구분 순위 라벨 — KO `지하 #158` / `메이저 #12`, JA `地下 #158` / `メジャー #12` */
  function chipRankLabel(info, lang) {
    if (!info || info.tierRank === null) return "";
    if (info.tier === "major") return (lang === "ja" ? "メジャー #" : "메이저 #") + info.tierRank;
    return (lang === "ja" ? "地下 #" : "지하 #") + info.tierRank;
  }

  function chipRankBadgeNode(info, lang) {
    var ko = chipRankLabel(info, "ko");
    var ja = chipRankLabel(info, "ja");
    var b = el("span", "chip-rank-badge " + (info.tier === "major" ? "is-major" : "is-underground"),
      lang === "ja" ? ja : ko);
    b.setAttribute("data-ko", ko);
    b.setAttribute("data-ja", ja);
    b.setAttribute("data-chip-rank", String(info.tierRank));
    b.setAttribute("data-chip-rank-tier", info.tier);
    if (info.rank !== null) b.setAttribute("data-rank", String(info.rank));
    if (info.followersSum !== null) b.setAttribute("data-followers-sum", String(info.followersSum));
    b.setAttribute("aria-hidden", "true");
    return b;
  }

  /* 칩 하나에 배지 반영 — 데이터 없으면 배지 없음, 이미 있으면 글자·언어만 동기화(중복 배지 금지). */
  function decorateChipBadge(chip, lang) {
    if (!chip || typeof chip.querySelector !== "function") return;
    var info = chipRankInfo(chipTeamName(chip));
    var cur = chip.querySelector(".chip-rank-badge");
    if (!info || info.tierRank === null) {
      if (cur && cur.parentNode === chip && typeof chip.removeChild === "function") chip.removeChild(cur);
      return;
    }
    var ko = chipRankLabel(info, "ko");
    var ja = chipRankLabel(info, "ja");
    if (cur) {
      cur.textContent = lang === "ja" ? ja : ko;
      cur.setAttribute("data-ko", ko);
      cur.setAttribute("data-ja", ja);
      cur.setAttribute("data-chip-rank", String(info.tierRank));
      cur.setAttribute("data-chip-rank-tier", info.tier);
      if (info.rank !== null) cur.setAttribute("data-rank", String(info.rank));
      if (info.followersSum !== null) cur.setAttribute("data-followers-sum", String(info.followersSum));
      return;
    }
    chip.appendChild(chipRankBadgeNode(info, lang));
  }

  function chipSortTuple(chip) {
    var info = chipRankInfo(chipTeamName(chip));
    var has = !!(info && info.followersSum !== null);
    return {
      has: has,
      sum: has ? info.followersSum : 0,
      rank: (has && info.rank !== null) ? info.rank : Number.MAX_SAFE_INTEGER
    };
  }

  function isTeamLinkChip(node) {
    return !!(node && node.nodeType === 1 && node.classList &&
      node.classList.contains("act-chip") && node.classList.contains("team-link"));
  }

  /* 한 출연 줄(.ei-val)의 팀 칩만 팔로워 합계 내림차순으로 — 기존 노드를 각자 슬롯 자리에 다시 끼워 넣는다. */
  function sortChipRow(row) {
    if (!row || !row.childNodes) return false;
    var chips = [];
    for (var i = 0; i < row.childNodes.length; i++) {
      if (isTeamLinkChip(row.childNodes[i])) chips.push(row.childNodes[i]);
    }
    if (chips.length < 2) return false;
    var items = chips.map(function (chip, idx) {
      var tu = chipSortTuple(chip);
      return { chip: chip, idx: idx, has: tu.has, sum: tu.sum, rank: tu.rank };
    });
    items.sort(function (a, b) {
      if (a.has !== b.has) return a.has ? -1 : 1;
      if (a.has && a.sum !== b.sum) return b.sum - a.sum;
      if (a.has && a.rank !== b.rank) return a.rank - b.rank;
      return a.idx - b.idx;                    // 동률·미랭킹은 원래 DOM 순서(안정 정렬)
    });
    var same = true;
    for (var k = 0; k < items.length; k++) {
      if (items[k].chip !== chips[k]) { same = false; break; }
    }
    if (same) return false;
    var slots = [];
    for (var j = 0; j < row.childNodes.length; j++) {
      if (isTeamLinkChip(row.childNodes[j])) slots.push(j);
    }
    for (var s = 0; s < slots.length; s++) {
      var target = row.childNodes[slots[s]];
      var want = items[s].chip;
      if (target === want) continue;
      if (want.parentNode === row && typeof row.removeChild === "function") row.removeChild(want);
      if (typeof row.insertBefore === "function") row.insertBefore(want, target);
    }
    return true;
  }

  /* 화면의 모든 출연 칩에 배지를 입히고 출연 줄을 정렬한다(랭킹 데이터가 이미 있을 때만). */
  function refreshChipRank() {
    if (!followerTeamMap || typeof document.querySelectorAll !== "function") return 0;
    var lang = getLang();
    var chips = document.querySelectorAll(".act-chip.team-link[data-team]");
    if (!chips || !chips.length) return 0;
    var rows = [];
    for (var i = 0; i < chips.length; i++) {
      var chip = chips[i];
      decorateChipBadge(chip, lang);
      var row = chip.parentNode;
      if (row && row.classList && row.classList.contains("ei-val") && rows.indexOf(row) < 0) rows.push(row);
    }
    for (var r = 0; r < rows.length; r++) sortChipRow(rows[r]);
    return chips.length;
  }

  var chipRankLoading = false;
  function ensureChipRankLoaded() {
    if (followerTeamMap) { refreshChipRank(); return; }
    if (chipRankLoading) return;
    chipRankLoading = true;
    loadFollowers().then(function () {
      chipRankLoading = false;
      refreshChipRank();
    }).catch(function () { chipRankLoading = false; });
  }

  /* 청크로 카드가 채워진 뒤(템플릿 onChunkInflated) — 데이터가 아직 없으면 열려 있는 카드일 때만 부른다. */
  function chipRankOnInflate() {
    if (!followerTeamMap) {
      var openChips = typeof document.querySelectorAll === "function"
        ? document.querySelectorAll(".ticket.open .act-chip.team-link[data-team]") : [];
      if (openChips && openChips.length) ensureChipRankLoaded();
      return;
    }
    refreshChipRank();
  }

  function initChipRank() {
    if (typeof document.querySelectorAll !== "function") return;
    var openChips = document.querySelectorAll(".ticket.open .act-chip.team-link[data-team]");
    if (openChips && openChips.length) ensureChipRankLoaded();
  }

  /* ── 그룹명 칩 옆 미니 공식 SNS 아이콘 (X · Instagram · YouTube · TikTok) — 단독 출연 카드 전용 ──
   *  - 있는 링크만 깔끔하게: 터치 높이는 크게 키우지 않고 간격만 짜임새 있게.
   *  - 1차 출처는 team_social.json, 없으면 team.links 폴백. */
  function buildSoloSnsBlock(name, team) {
    var list = snsLinksFor(name, team);
    if (!list.length) return null;
    var lang = getLang();
    var box = el("span", "solo-sns");
    list.forEach(function (item) {
      var a = document.createElement("a");
      a.className = "solo-sns-btn solo-sns-btn--" + item.key;
      a.href = item.url;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.setAttribute("data-sns", item.key);
      var labelKo = I18N.ko.snsAria(name, item.label);
      var labelJa = I18N.ja.snsAria(name, item.label);
      a.setAttribute("data-sns-ko", labelKo);
      a.setAttribute("data-sns-ja", labelJa);
      a.setAttribute("aria-label", lang === "ja" ? labelJa : labelKo);
      a.setAttribute("title", item.label);
      a.innerHTML = SNS_ICON_SVG[item.key] || "";
      box.appendChild(a);
    });
    return box;
  }

  /* 출연 1팀 카드의 그룹명 칩 바로 뒤(멤버 블록 앞)에 미니 SNS 아이콘을 끼운다. */
  function applySoloSnsBlock(card, lookup) {
    var row = soloLineupRow(card);
    if (!row) return false;
    if (row.getAttribute && row.getAttribute("data-solo-sns")) return false;
    var name = soloTeamName(row);
    if (!name) return false;
    var team = null;
    if (typeof lookup === "function") team = lookup(name);
    else if (teamMap) team = teamMap.get(normName(name)) || null;
    var box = buildSoloSnsBlock(name, team);
    if (!box) return false;                          // 링크 있는 SNS 없음 → 아이콘 줄 자체를 안 만든다
    var val = (row.querySelector && row.querySelector(".ei-val")) || row;
    if (!val || typeof val.appendChild !== "function") return false;
    var members = (typeof val.querySelector === "function") ? val.querySelector(".solo-members") : null;
    if (members && typeof val.insertBefore === "function") val.insertBefore(box, members);
    else val.appendChild(box);
    row.setAttribute("data-solo-sns", "1");
    return true;
  }

  /* 📊 열린 공연 카드 안 멤버 미리보기(.solo-members) 순서를 모달과 같은 기준
   *    (SNS 합계 X+IG+TT 내림차순 · 동률/미실측은 X 팔로워·랭킹순 · 원래 순서)으로 맞춘다.
   *    데이터(idol_member_sns.json · idol_member_followers.json)가 도착할 때마다 다시 불러 준다. */
  function resortSoloMemberBlocks() {
    if (typeof document === "undefined" || !document.querySelectorAll) return;
    var blocks = document.querySelectorAll(".solo-members");
    Array.prototype.forEach.call(blocks, function (block) {
      var teamName = (block.getAttribute && block.getAttribute("data-team")) || "";
      if (!teamName || !teamMap) return;
      var team = teamMap.get(normName(teamName)) || null;
      if (!team) return;
      var grid = null;
      var bkids = block.childNodes || [];
      for (var i = 0; i < bkids.length; i++) {
        var bk = bkids[i];
        if (bk && bk.nodeType === 1 && String(bk.className || "").split(/\s+/).indexOf("solo-members-grid") >= 0) { grid = bk; break; }
      }
      if (!grid) return;
      var nodes = [], byName = {};
      var gkids = grid.childNodes || [];
      for (var j = 0; j < gkids.length; j++) {
        var n = gkids[j];
        if (!n || n.nodeType !== 1 || String(n.className || "").split(/\s+/).indexOf("solo-member") < 0) continue;
        var key = (n.getAttribute && n.getAttribute("data-m-name")) || "";
        nodes.push(n);
        if (!byName[key]) byName[key] = [];
        byName[key].push(n);
      }
      if (nodes.length < 2) return;
      var sorted = sortMemberProfilesBySns(memberProfilesView(team), team);
      if (sorted.length !== nodes.length) return;
      var ordered = [], used = {};
      for (var k = 0; k < sorted.length; k++) {
        var nm = String(sorted[k].name || "");
        var arr = byName[nm];
        var idx = used[nm] || 0;
        if (!arr || idx >= arr.length) return;   // 매칭 실패 — 순서를 건드리지 않는다
        used[nm] = idx + 1;
        ordered.push(arr[idx]);
      }
      var same = true;
      for (var t = 0; t < nodes.length; t++) { if (nodes[t] !== ordered[t]) { same = false; break; } }
      if (same) return;
      while (grid.childNodes.length) grid.removeChild(grid.childNodes[0]);
      for (var q = 0; q < ordered.length; q++) grid.appendChild(ordered[q]);
    });
  }

  var soloMemberSnsLoading = false;
  function ensureSoloMemberSnsLoaded() {
    if (memberSnsByHandle) { resortSoloMemberBlocks(); return; }
    if (soloMemberSnsLoading) return;
    if (typeof document === "undefined" || !document.querySelectorAll) return;
    if (!document.querySelectorAll(".solo-members").length) return;   // 멤버 미리보기 없음 → 불필요한 로드 안 함
    soloMemberSnsLoading = true;
    loadMemberSns().then(function () {
      soloMemberSnsLoading = false;
      resortSoloMemberBlocks();
    }).catch(function () { soloMemberSnsLoading = false; });
  }

  var soloLoading = false;
  var soloSnsLoading = false;
  var soloSnsDeadLoading = false;
  var soloRankLoading = false;
  function renderSoloForOpenCard(card) {
    if (!card || !card.classList || !card.classList.contains("open")) return;
    var row = soloLineupRow(card);
    if (!row) return;
    if (row.getAttribute && row.getAttribute("data-solo-members") === "skip") return;
    if (!soloTeamName(row)) {                        // 2팀 이상(합동)·출연 없음 — 기존 그대로
      if (row.setAttribute) row.setAttribute("data-solo-members", "skip");
      return;
    }
    if (teamMap) {
      applySoloMemberBlock(card);
    } else if (!soloLoading) {
      soloLoading = true;
      loadTeams().then(function () {
        soloLoading = false;
        var open = document.querySelectorAll ? document.querySelectorAll(".ticket.open") : [];
        Array.prototype.forEach.call(open, function (c) { applySoloMemberBlock(c); });
        ensureSoloMemberSnsLoaded();
        resortSoloMemberBlocks();
      }).catch(function () { soloLoading = false; });
    }
    // 📊 멤버 미리보기 순서 — 모달과 같은 SNS 합계(X+IG+TT) 기준. 데이터 도착 시 다시 정렬한다.
    ensureSoloMemberSnsLoaded();
    // 🔗 미니 공식 SNS 아이콘 — team_social.json 이 도착한 뒤에 붙인다. 실패하면 links 폴백으로 붙인다.
    //    🧹 죽은 링크(not_found) 목록이 아직 없으면 먼저 불러온 뒤에 그린다(죽은 아이콘을 먼저 그리지 않게).
    if (!snsNotFoundMap && !snsNotFoundError) {
      if (!soloSnsDeadLoading) {
        soloSnsDeadLoading = true;
        loadSnsNotFound().then(function () { soloSnsDeadLoading = false; })
          .catch(function () { soloSnsDeadLoading = false; })
          .then(function () {
            var open = document.querySelectorAll ? document.querySelectorAll(".ticket.open") : [];
            Array.prototype.forEach.call(open, function (c) { renderSoloForOpenCard(c); });
          });
      }
    } else if (socialMap || socialError) {
      applySoloSnsBlock(card);
    } else if (!soloSnsLoading) {
      soloSnsLoading = true;
      loadSocial().then(function () {
        soloSnsLoading = false;
        var open = document.querySelectorAll ? document.querySelectorAll(".ticket.open") : [];
        Array.prototype.forEach.call(open, function (c) { applySoloSnsBlock(c); });
      }).catch(function () {
        soloSnsLoading = false;
        socialError = true;
        var open = document.querySelectorAll ? document.querySelectorAll(".ticket.open") : [];
        Array.prototype.forEach.call(open, function (c) { applySoloSnsBlock(c); });
      });
    }
    // 🏆 팀 랭킹·멤버 팔로워 배지 — 랭킹 데이터가 도착하면 열린 공연 카드에 배지를 붙인다.
    //    (실패해도 카드 기본 동작은 그대로)
    if (followerTeamMap) {
      applySoloRankBadge(card);
      applySoloFollowerBadges(card);
      resortSoloMemberBlocks();
    } else if (!soloRankLoading) {
      soloRankLoading = true;
      loadFollowers().then(function () {
        soloRankLoading = false;
        var open = document.querySelectorAll ? document.querySelectorAll(".ticket.open") : [];
        Array.prototype.forEach.call(open, function (c) { applySoloRankBadge(c); applySoloFollowerBadges(c); });
        resortSoloMemberBlocks();
      }).catch(function () { soloRankLoading = false; });
    }
  }

  /* 상세(상세 · 팁) 열림 클릭을 감지 — #list 핸들러가 .open 을 먼저 토글한 뒤 버블링으로 도착한다. */
  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("click", function (e) {
      var t = e.target && e.target.closest ? e.target.closest("[data-toggle]") : null;
      if (!t) return;
      var card = t.closest(".ticket");
      if (!card) return;
      if (card.classList && card.classList.contains("open")) {
        renderSoloForOpenCard(card);
        // 🏷 출연 칩 구분 순위 배지·정렬 — 카드를 펼쳐 출연 칩이 보일 때 랭킹 데이터를 1회만 불러온다.
        if (card.querySelector && card.querySelector(".act-chip.team-link[data-team]")) ensureChipRankLoaded();
      }
    });
  }

  /* 언어 전환(KO/JA) — 멤버 이름은 data-ko/data-ja 로 템플릿이 바꾸고, 여기서는 aria-label 만 맞춘다. */
  function refreshSoloLabels() {
    if (!document.querySelectorAll) return;
    var lang = getLang();
    Array.prototype.forEach.call(document.querySelectorAll(".solo-member-x[data-x-ko]"), function (a) {
      var v = a.getAttribute(lang === "ja" ? "data-x-ja" : "data-x-ko");
      if (v) a.setAttribute("aria-label", v);
    });
    Array.prototype.forEach.call(document.querySelectorAll(".solo-sns-btn[data-sns-ko]"), function (a) {
      var v = a.getAttribute(lang === "ja" ? "data-sns-ja" : "data-sns-ko");
      if (v) a.setAttribute("aria-label", v);
    });
    var label = (I18N[lang] || I18N.ko).memberSection;
    Array.prototype.forEach.call(document.querySelectorAll(".solo-members"), function (b) {
      b.setAttribute("aria-label", label);
    });
    refreshSoloRankBadges();
    // 언어 전환(applyLang)이 [data-ko][data-ja] 칩의 textContent 를 갈아끼운 뒤 — 출연 칩 배지를 다시 입힌다.
    refreshChipRank();
  }
  if (typeof MutationObserver !== "undefined" && typeof document !== "undefined" && document.documentElement) {
    try {
      new MutationObserver(refreshSoloLabels).observe(document.documentElement, {
        attributes: true,
        attributeFilter: ["data-lang"]
      });
    } catch (err) { /* 언어 전환 관찰에 실패해도 나머지는 그대로 동작 */ }
  }

  function renderModal() {
    if (!content || !current) return;
    var tr = t();
    var lang = getLang();
    var team = current.team || {};
    var name = team.name || current.name;
    content.innerHTML = "";

    renderHero(team, name, content);

    var body = el("div", "tc-body");
    content.appendChild(body);

    if (current.loading) {
      var loading = el("div", "tc-loading");
      loading.appendChild(el("div", "tc-spinner"));
      loading.appendChild(el("span", null, tr.loading));
      body.appendChild(loading);
      return;
    }

    if (current.error) {
      var errBox = el("p", "tc-missing", tr.error);
      body.appendChild(errBox);
      body.appendChild(makeOshiToggle(team, name));
      body.appendChild(makeBoardCta(name));
      appendAux(body, name);
      var ctaErr = makeCta(name);
      body.appendChild(ctaErr);
      return;
    }

    var video = current.video || (videoMap ? videoMap.get(normName(name)) : null);
    var displayName = (lang === "ko" && team && team.nameKo) ? team.nameKo : name;

    // 💗 오시 등록 토글 — 팀 프로필 카드 안에서 바로 내 오시로 등록/해제
    body.appendChild(makeOshiToggle(team, name));
    // 👑 오시 게시판 — 승인된 팀은 게시판으로, 아직이면 게시판장 신청 안내로 연결
    body.appendChild(makeBoardCta(name));

    if (!current.team) {
      body.appendChild(el("p", "tc-missing", tr.missing));
      var missVideo = renderVideoSection(video, displayName);
      if (missVideo) body.appendChild(missVideo);
      appendAux(body, name);
      body.appendChild(makeCta(name));
      body.appendChild(el("p", "tc-note", tr.note));
      return;
    }

    // KO 소개는 KO 원문(team.bio)만 — 일본어 bioJa 만 있는 팀은 KO 모달에서 소개를 비운다
    var bio = lang === "ja" ? (team.bioJa || team.bio) : (team.bio || "");
    bio = soloBioText(bio, lang, team);
    if (bio) {
      // 2027-01-01 — 문장부호(。 、 ！ ？ ! ? ） )) 외톨이 줄바꿈 방지(IMG_5626): 앞 낱말과 nw span 으로 묶는다
      var bioEl = el("p", "tc-bio");
      appendJaPunct(bioEl, bio);
      body.appendChild(bioEl);
    }

    // 🔒 초등학생 멤버 개인정보 보호 안내(2026-12-30 #114992) — 사진·멤버 X 링크를 싣지 않는 이유
    var privacyNotice = privacyNoticeText(team, lang);
    if (privacyNotice) {
      var pn = el("p", "tc-privacy-notice");
      pn.setAttribute("data-privacy-notice", "1");
      appendJaPunct(pn, privacyNotice);
      body.appendChild(pn);
    }

    var base = lang === "ja" ? (team.base || team.baseKo) : (team.baseKo || team.base);
    var memberList = (lang === "ko" && Array.isArray(team.membersKo)) ? team.membersKo : team.members;
    var members = membersView(memberList, lang);
    var memberProfiles = renderMemberProfiles(team, lang);
    if (base || (members && !memberProfiles)) {
      var meta = el("dl", "tc-meta");
      if (base) {
        var row = el("div", "tc-meta-row");
        row.appendChild(el("dt", "tc-meta-key", tr.base));
        row.appendChild(el("dd", "tc-meta-val", base));
        meta.appendChild(row);
      }
      if (members && !memberProfiles) {
        var mrow = el("div", "tc-meta-row");
        mrow.appendChild(el("dt", "tc-meta-key", tr.members));
        var mval = el("dd", "tc-meta-val");
        var mwrap = el("div", "tc-members");
        mwrap.appendChild(el("span", "tc-member-count", members.count));
        members.names.forEach(function (memberName) {
          mwrap.appendChild(el("span", "tc-member-chip", memberName));
        });
        mval.appendChild(mwrap);
        mrow.appendChild(mval);
        meta.appendChild(mrow);
      }
      body.appendChild(meta);
    }

    if (memberProfiles) body.appendChild(memberProfiles);

    // 📸 체키·특전회 요금 — 공식 출처에서 확인된 팀만 표시(없는 팀은 섹션 자체를 넣지 않는다).
    var chekiSection = renderCheki(findCheki(team.name || name), displayName);
    if (chekiSection) body.appendChild(chekiSection);

    // 🔗 공식 SNS 아이콘 버튼 (X · Instagram · YouTube) — team_social.json 우선, 실패 시 links 폴백.
    //    같은 링크가 아래 tc-link 텍스트 버튼으로 또 나오지 않게 snsKeys 는 renderLinks 에서 뺀다.
    var snsKeys = renderSnsLinks(body, name, team);
    var linkCount = renderLinks(body, team, snsKeys);

    var videoSection = renderVideoSection(video, displayName);
    if (videoSection) body.appendChild(videoSection);

    body.appendChild(makeCta(name));
    appendAux(body, name);

    if (!bio && !base && !members && !linkCount && !snsKeys.length && !videoSection && !memberProfiles && !chekiSection && !safeUrl(team.photo)) {
      body.appendChild(el("p", "tc-note", tr.missing));
    } else {
      body.appendChild(el("p", "tc-note", tr.note));
    }
  }

  function makeCta(name) {
    var tr = t();
    var btn = el("button", "tc-cta");
    btn.type = "button";
    btn.appendChild(el("span", null, "📅"));
    btn.appendChild(el("span", null, tr.cta));
    btn.addEventListener("click", function () { viewOtherShows(name); });
    return btn;
  }

  /* 「이 팀의 다른 공연 보기」: 먼저 모달을 닫고, 팝업이 완전히 숨겨진 뒤(overlay.hidden = true)
     팀명으로 필터링 — 화면 위에서부터 팀 필터 안내 바 → 팀 공연 달력 → 공연 카드 목록 순으로 보여 준다 */
  function viewOtherShows(name) {
    closeTeamCard(function () { applyOtherShows(name); });
  }

  function applyOtherShows(name) {
    var input = document.getElementById("search");
    if (!input) {
      // 랭킹처럼 공연 검색 필드가 없는 페이지 → idol-stay 팀 필터(예정 공연 목록)로 이동.
      try {
        if (typeof window !== "undefined" && window.location) {
          var q = "team=" + encodeURIComponent(name);
          if (getLang() === "ja") q += "&lang=ja";
          window.location.href = "idol-stay.html?" + q;
          return;
        }
      } catch (err) { /* 이동 실패해도 이하 로직은 그대로 */ }
      return;
    }

    // idol-stay.html 의 팀 필터(안내 바·팀 공연 달력·목록·스크롤)가 있으면 그쪽에 맡긴다.
    if (typeof window !== "undefined" && window.OshisteTeamFilter && typeof window.OshisteTeamFilter.apply === "function") {
      if (window.OshisteTeamFilter.apply(name)) return;
    }

    // 폴백(팀 달력이 없는 페이지): 페이지 전역 필터 변수 초기화 (모든 예정 공연이 보이도록)
    try {
      if (typeof activeCat !== "undefined") activeCat = "all";
      if (typeof activeRegion !== "undefined") activeRegion = "all";
      if (typeof activeGenders !== "undefined" && activeGenders.clear) activeGenders.clear();
      if (typeof activeFormats !== "undefined" && activeFormats.clear) activeFormats.clear();
      if (typeof activeCategories !== "undefined" && activeCategories.clear) activeCategories.clear();
      if (typeof activeGenres !== "undefined" && activeGenres.clear) activeGenres.clear();
      if (typeof activeTargets !== "undefined" && activeTargets.clear) activeTargets.clear();
      if (typeof includeAuto !== "undefined") includeAuto = true;
      if (typeof includeUser !== "undefined") includeUser = true;
      if (typeof activeMonth !== "undefined") activeMonth = "";
    } catch (err) { /* 페이지 스크립트가 전역을 노출하지 않아도 검색 자체는 동작 */ }

    document.querySelectorAll("#cat-filters .chip").forEach(function (c) {
      c.classList.toggle("active", c.getAttribute("data-cat") === "all");
    });
    document.querySelectorAll("#region-filters .chip").forEach(function (c) {
      c.classList.remove("active");
    });
    ["gender-filters", "format-filters", "category-filters", "genre-filters", "target-filters"].forEach(function (id) {
      var root = document.getElementById(id);
      if (root) root.querySelectorAll(".chip.active").forEach(function (c) { c.classList.remove("active"); });
    });
    // #month-tabs 와 0件 월 칩이 옮겨 다니는 #month-zero-chips 의 활성 표시도 함께 비운다
    document.querySelectorAll("#month-tabs .month-tab, #month-zero-chips .month-tab").forEach(function (tab) {
      tab.classList.remove("active");
      tab.setAttribute("aria-selected", "false");
    });

    input.value = name;
    var clearBtn = document.getElementById("clear-search");
    if (clearBtn) clearBtn.classList.add("show");
    input.dispatchEvent(new Event("input", { bubbles: true }));

    setTimeout(function () {
      var target = document.getElementById("team-cal") || document.getElementById("list") || document.querySelector(".controls");
      if (!target) return;
      try { target.scrollIntoView({ behavior: "smooth", block: "start" }); }
      catch (err) { target.scrollIntoView(); }
    }, 80);
  }

  /* 출연 칩 클릭 위임 */
  document.addEventListener("click", function (e) {
    var chip = e.target && e.target.closest ? e.target.closest(".act-chip.team-link") : null;
    if (!chip) return;
    e.preventDefault();
    e.stopPropagation();
    var name = (chip.getAttribute("data-team") || chip.textContent || "").replace(/[›\s]+$/g, "").trim();
    if (!name) return;
    var card = chip.closest(".ticket");
    var fallback = {};
    if (card) {
      fallback = {
        gender: card.getAttribute("data-gender") || "",
        category: card.getAttribute("data-category") || "",
        genres: card.getAttribute("data-genres") || "",
        target: card.getAttribute("data-target") || ""
      };
    }
    openTeamCard(name, chip, fallback);
  });

  /* 「다른 공연 보기」로 월 필터를 비운 뒤 검색어까지 지우면 기본 월 탭으로 복귀 */
  function restoreDefaultMonth() {
    var input = document.getElementById("search");
    if (!input || input.value.trim()) return;
    try {
      if (typeof activeMonth !== "undefined" && activeMonth === "") {
        var mt = document.getElementById("month-tabs");
        var def = ((mt && mt.getAttribute("data-default")) || "").slice(0, 7);
        if (!def) return;
        activeMonth = def;
        if (mt) {
          mt.querySelectorAll(".month-tab").forEach(function (tab) {
            var on = tab.getAttribute("data-month") === activeMonth;
            tab.classList.toggle("active", on);
            tab.setAttribute("aria-selected", on ? "true" : "false");
          });
        }
        if (typeof syncFavsAndFilter === "function") syncFavsAndFilter();
      }
    } catch (err) { /* 페이지 스크립트 전역에 접근할 수 없으면 기존 동작 유지 */ }
  }

  function initSearchMonthRestore() {
    var input = document.getElementById("search");
    if (input) {
      input.addEventListener("input", function () {
        if (!input.value.trim()) restoreDefaultMonth();
      });
    }
    var clear = document.getElementById("clear-search");
    if (clear) {
      clear.addEventListener("click", function () {
        setTimeout(restoreDefaultMonth, 0);
      });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initSearchMonthRestore);
    document.addEventListener("DOMContentLoaded", initChipRank);
  } else {
    initSearchMonthRestore();
    initChipRank();
  }

  window.OshisteTeamCard = {
    open: openTeamCard,
    close: closeTeamCard,
    viewOtherShows: viewOtherShows,
    _norm: normName,
    _initials: initialsOf,
    _solo: {
      teamName: soloTeamName,
      lineupRow: soloLineupRow,
      build: buildSoloMemberBlock,
      apply: applySoloMemberBlock,
      buildSns: buildSoloSnsBlock,
      applySns: applySoloSnsBlock,
      render: renderSoloForOpenCard,
      infoRow: soloInfoRow,
      buildRank: makeSoloRankBadge,
      applyRank: applySoloRankBadge,
      buildFollowerBadge: makeSoloMemberFollowerBadge,
      applyFollowers: applySoloFollowerBadges,
      syncRank: syncSoloRankBadge,
      syncMember: syncSoloMemberBadge,
      refreshBadges: refreshSoloRankBadges,
      resort: resortSoloMemberBlocks
    },
    _chipRank: {
      refresh: refreshChipRank,
      ensure: ensureChipRankLoaded,
      onInflate: chipRankOnInflate,
      info: chipRankInfo,
      label: chipRankLabel,
      sortRow: sortChipRow
    },
    _social: { load: loadSocial, find: findSocial, links: snsLinksFor },
    protectJaPunctHtml: protectJaPunctHtml,
    appendJaPunct: appendJaPunct,
    _snsNotFound: { load: loadSnsNotFound, isNotFound: isSnsNotFound },
    _followers: {
      load: loadFollowers, team: findTeamRank, member: findMemberRank,
      compact: compactFollowers, exact: exactFollowers, handle: handleFromXUrl,
      comparedTo: function () { return followerComparedTo; }, delta: teamRankDeltaEl
    },
    _memberSns: {
      load: loadMemberSns, record: findMemberSnsRecord,
      rankOf: memberSnsRankOf,
      ranks: function () { return memberSnsRanks; },
      competitionRanks: competitionRanks,
      total: memberSnsTotal,
      sortProfiles: sortMemberProfilesBySns
    },
    _ui: { soloBio: soloBioText, memberCount: memberCountOf },
    oshiKeyOf: oshiKeyOf,
    readOshi: readOshiList,
    toggleOshi: toggleOshiKey,
    OSHI_KEY: OSHI_KEY
  };
})();
