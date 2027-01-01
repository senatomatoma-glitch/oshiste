/* 오시스테 — 멤버·그룹 X 팔로워 랭킹 (ranking.html)
 * data/idol_member_followers.json 하나를 읽어 멤버 랭킹 · 그룹 합계 랭킹을 그린다.
 * - 언어 전환은 landing.js(data-ko/data-ja)와 같은 저장값(pref:lang)을 쓰고,
 *   동적으로 그리는 목록·placeholder·aria 는 이 파일이 언어에 맞춰 다시 그린다.
 * - HTML 은 esc() 로 이스케이프한다(외부 데이터는 텍스트로만 쓴다).
 * - 서버로 보내는 값은 없다. GA4(OshisteGA4.event)만 탭·검색·그룹 필터 이벤트를 보낸다.
 */
(function () {
  "use strict";

  var DATA_URL = "data/idol_member_followers.json";
  /* 🌐 SNS 합계(팬파워) — X(그룹 멤버 합계) + YouTube 구독자 + Instagram 팔로워 + TikTok 팔로워 실측 합계.
   * 2026-12-30 세나님 확정 #116554 · 유키 제안 #116625 · 미유 IG 전수 #116738 · TikTok 전수 통합(ok 785 → 정제 582).
   *  수집하지 않은 플랫폼은 0 이 아니라 null(미수집)이라 값이 없는 칸은 「미수집 / 未収集」으로 그린다. */
  var SNS_DATA_URL = "data/idol_sns_totals.json";
  /* 🌐 SNS 합계 멀티 토글 칩 (2026-12-30 #117315~#117365) — 유저가 켠 플랫폼만 더해 합계·순위를 실시간 재계산.
   *  기본은 X만 ON(#117365: X는 전 1,390팀이 보유 → 첫 화면이 100% 공평한 비교). */
  var SNS_PLAT_KEYS = ["x", "youtube", "instagram", "tiktok"];
  var SNS_PLAT_LABEL = { x: "X", youtube: "YouTube", instagram: "Instagram", tiktok: "TikTok" };
  var SNS_PLAT_SHORT = { x: "X", youtube: "YT", instagram: "IG", tiktok: "TT" };
  /* 👤 멤버 랭킹 SNS 멀티 토글 칩 (2026-12-31 #118129) — [X] 기본 ON · Instagram · TikTok 3개.
   *  데이터는 data/idol_member_sns.json 을 IG/TT 를 처음 켤 때만 lazy-load.
   *  [X] 단독이면 기존 멤버 랭킹(증감 ▲/▼ · 기간 탭)을 1바이트도 바꾸지 않는다. */
  var MEMBER_SNS_DATA_URL = "data/idol_member_sns.json";
  var MEMBER_SNS_PLAT_KEYS = ["x", "instagram", "tiktok"];
  /* 증감 기간 탭 — 2026-12-30 세나님 확정 #114489·#114494: 증감수는 주 / 월 / 분기 / 반년 / 연도.
   *  - 주(7일)는 기존 기본값(문서의 comparedTo = 가장 가까운 과거 스냅샷)을 그대로 쓴다.
   *  - 월(30)·분기(90)·반년(180)·연도(365)는 「오늘 - 기간일」 이전에 있는 스냅샷 중 가장 최근 것을 골라
   *    data/follower_snapshots/<날짜>.json 을 동적으로 읽어 followersDelta · rankDelta · tierRankDelta 를 다시 계산한다.
   *  - 그 기간만큼 오래된 스냅샷이 아직 없으면(현재는 2026-12-28 최초 스냅샷뿐) 숫자를 지어내지 않고
   *    「데이터 축적 중」 안내만 보여 준다. 스냅샷이 쌓이면 자동으로 활성화된다. */
  var SNAPSHOTS_BASE = "data/follower_snapshots/";
  var PERIODS = [
    { key: "week", days: 7 },
    { key: "month", days: 30 },
    { key: "quarter", days: 90 },
    { key: "half", days: 180 },
    { key: "year", days: 365 }
  ];
  var PERIOD_KEYS = ["week", "month", "quarter", "half", "year"];
  var YMD_RE = /^(\d{4})-(\d{2})-(\d{2})$/;

  var STR = {
    ko: {
      docTitle: "오시스테 · 🏆 멤버·그룹 X 팔로워 랭킹",
      metaDesc: "오시스테에 수록된 아이돌 멤버와 그룹의 X 팔로워 수를 멤버별·그룹 합계별로 순위를 매겨 보여 주는 랭킹 페이지. 멤버 사진·이름·그룹·개인 X 링크와 집계 시점을 함께 확인하고, 그룹 필터와 검색으로 원하는 멤버를 찾아보세요.",
      ariaLang: "언어 전환",
      searchPh: "멤버 이름·핸들·그룹 검색",
      searchAria: "멤버 검색",
      filterAria: "그룹 필터",
      tabAria: "랭킹 구분",
      allTeams: "전체 그룹",
      result: function (shown, total) { return "전체 " + total + "명 중 " + shown + "명 표시"; },
      resultTeams: function (n) { return "그룹 " + n + "팀"; },
      partial: function (c, t) { return "일부 집계 " + c + "/" + t + "명"; },
      full: function (c, t) { return "전체 집계 " + c + "/" + t + "명"; },
      counted: function (c, t) { return "멤버 " + t + "명 중 " + c + "명 집계"; },
      officialX: "𝕏 공식 X",
      officialFollowers: function (txt) { return "공식 X 팔로워 " + txt; },
      noOfficialFollowers: "공식 X 팔로워 —",
      followersAria: function (n) { return n + " 팔로워"; },
      noMembers: "검색 조건에 맞는 멤버가 없어요.",
      noTeams: "아직 집계된 그룹이 없어요.",
      asof: function (d) { return "집계 시점: " + d + " · X 팔로워 수는 수집 시점 기준"; },
      status: function (label, shown) {
        return "📊 " + label + " 기준 · 집계 완료 (" + exactNumber(shown) + "명 게재)";
      },
      statusDone: function (label, shown) {
        return "📊 " + label + " 기준 · 집계 완료 (" + exactNumber(shown) + "명 게재)";
      },
      sample: "🧪 샘플 데이터 — 지금 보이는 팔로워 수는 실제 수치가 아닙니다. 실제 집계가 끝나면 교체됩니다.",
      stale: "오래됨",
      teamLinkAria: function (team) { return team + " 공연·숙소 보기"; },
      handleAria: function (name) { return name + " X 프로필"; },
      deltaNotePending: "📈 다음 주 갱신부터 전주 대비 등락 표시",
      deltaNoteCompared: function (d) { return "📈 전주 대비 등락 (" + d + " 기준)"; },
      deltaNoteRange: function (from, to) { return "📈 " + from + " → " + to + " 비교"; },
      newsPeriod: function (range) { return range + " 기준"; },
      periodAria: "증감 기간 선택",
      periods: { week: "주", month: "월", quarter: "분기", half: "반년", year: "연도" },
      periodWide: { week: "전주 대비", month: "전월 대비", quarter: "전분기 대비", half: "반년 대비", year: "전년 대비" },
      deltaNotePeriod: function (wide, d) { return "📈 " + wide + " 등락 (" + d + " 기준)"; },
      accumulating: function (start, ym) { return "데이터 축적 중 · 집계 시작: " + start + " (약 " + ym + "부터 표시 예정)"; },
      periodLoadError: "기간 데이터를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.",
      deltaUpAria: function (n) { return "전주 대비 " + n + "위 상승"; },
      deltaDownAria: function (n) { return "전주 대비 " + n + "위 하락"; },
      deltaSameAria: "전주 대비 순위 변동 없음",
      deltaNewAria: "전주 대비 신규 진입",
      fdeltaUpAria: function (n) { return "전주 대비 팔로워 " + n + "명 증가"; },
      fdeltaDownAria: function (n) { return "전주 대비 팔로워 " + n + "명 감소"; },
      fdeltaSameAria: "전주 대비 팔로워 변동 없음",
      loading: "랭킹을 불러오는 중…",
      error: "랭킹 데이터를 불러오지 못했어. 인터넷 연결을 확인하고 다시 시도해 줘.",
      sortAria: "정렬",
      tierMajor: "메이저",
      tierUnderground: "지하",
      newsWhyUp: "급증 계정 자동 보류 확인 중",
      newsWhyDown: "급감 계정 자동 보류 확인 중",
      newsHotUp: "급상승 화제",
      newsHotDown: "급감 확인 중",
      newsUp: "🔺 급증",
      newsDown: "🔻 급감",
      newsMore: function (n) { return "외 " + n + "명"; },
      newsUntil: function (d) { return "~" + d + "까지"; },
      newsGo: function (team) { return team + " 팀 프로필 보기"; },
      compChanged: "구성 변경 제외",
      compTitle: function (a, r, c) { return "멤버 구성 변경 — 추가 " + a + "명 · 제외 " + r + "명은 증감 비교에서 뺐어요 (공통 " + c + "명 기준)"; },
      snsResult: function (n) { return "SNS 합계 " + n + "팀"; },
      snsResultDyn: function (shown, total, sel) { return exactNumber(total) + "팀 중 " + exactNumber(shown) + "팀 표시 · " + sel + " 기준"; },
      snsEmpty: "아직 SNS 합계를 낼 수 있는 팀이 없어요.",
      snsTotalAria: function (txt) { return "SNS 합계 " + txt; },
      snsUncollected: "미수집",
      snsExcluded: "합계 제외",
      snsBadgeTitle: function (badge) { return "합계에 들어간 SNS: " + badge; },
      snsResetAll: "4개 모두 더하기",
      snsResetXOnly: "X만 보기",
      snsMinOne: "최소 1개는 켜 둬야 해요.",
      snsResultDynMembers: function (shown, total, sel) { return exactNumber(total) + "명 중 " + exactNumber(shown) + "명 표시 · " + sel + " 기준"; },
      snsEmptyMembers: "아직 멤버 SNS 합계를 낼 수 없어요.",
      snsResetAllMembers: "3개 모두 더하기",
      /* 2027-01-01 — 멤버 랭킹 SNS 기준 전환 칩(종합·X·Instagram·TikTok) + 카드 안 플랫폼 미니 순위 뱃지 */
      memberViewTotal: "종합",
      memberNoteTotal: "X·Instagram·TikTok 실측값을 합친 종합 순위예요. 실측값이 없는 플랫폼은 합계에서 빼요.",
      memberNoteSingle: function (label) { return label + " 실측값이 있는 멤버만 순위에 넣어요. 미수집·미개설 멤버는 빼요."; },
      memberNoteCombined: function (sel) { return "선택한 SNS(" + sel + ") 실측값만 더해 순위를 계산해요. 미수집은 합계에서 빼요."; },
      platRankAria: function (label, rank) { return label + " 전체 " + rank + "위"; },
      platRankAriaTier: function (tier, label, rank) { return tier + " " + label + " " + rank + "위"; },
      originAll: "전체",
      originRank: function (prefix, rank) { return prefix + " #" + rank; },
      regionRankAria: function (rank) { return "지역 " + rank + "위"; },
      suffix: "만"
    },
    ja: {
      docTitle: "推しステ · 🏆 メンバー・グループ フォロワーランキング",
      metaDesc: "推しステに収録されたアイドルメンバーとグループのXフォロワー数を、メンバー別・グループ合計別にランキングで表示。メンバー写真・名前・グループ・個人Xリンクと集計時点を一緒に確認でき、グループ絞り込みや検索で探せます。",
      ariaLang: "言語切替",
      searchPh: "メンバー名・ID・グループで検索",
      searchAria: "メンバー検索",
      filterAria: "グループ絞り込み",
      tabAria: "ランキング切替",
      allTeams: "すべてのグループ",
      result: function (shown, total) { return "全" + total + "人中 " + shown + "人表示"; },
      resultTeams: function (n) { return "グループ" + n + "組"; },
      partial: function (c, t) { return "一部集計 " + c + "/" + t + "人"; },
      full: function (c, t) { return "全体集計 " + c + "/" + t + "人"; },
      counted: function (c, t) { return "メンバー" + t + "人中" + c + "人集計"; },
      officialX: "𝕏 公式",
      officialFollowers: function (txt) { return "公式Xフォロワー " + txt; },
      noOfficialFollowers: "公式Xフォロワー —",
      followersAria: function (n) { return n + " フォロワー"; },
      noMembers: "検索条件に合うメンバーがいません。",
      noTeams: "まだ集計されたグループがいません。",
      asof: function (d) { return "集計時点: " + d + "・Xフォロワー数は収集時点基準"; },
      status: function (label, shown) {
        return "📊 " + label + " 時点・集計済み（" + exactNumber(shown) + "人掲載）";
      },
      statusDone: function (label, shown) {
        return "📊 " + label + " 時点・集計済み（" + exactNumber(shown) + "人掲載）";
      },
      sample: "🧪 サンプルデータ — 表示中のフォロワー数は実際の数値ではありません。実際の集計後に差し替わります。",
      stale: "更新が古い",
      teamLinkAria: function (team) { return team + " の公演・宿泊を見る"; },
      handleAria: function (name) { return name + " のXプロフィール"; },
      deltaNotePending: "📈 次回更新から前週比を表示",
      deltaNoteCompared: function (d) { return "📈 前週比の変動（" + d + " 基準）"; },
      deltaNoteRange: function (from, to) { return "📈 " + from + "〜" + to + " 比較"; },
      newsPeriod: function (range) { return range + " 比較"; },
      periodAria: "増減期間の選択",
      periods: { week: "週", month: "月", quarter: "四半期", half: "半年", year: "年" },
      periodWide: { week: "前週比", month: "前月比", quarter: "前四半期比", half: "半年比", year: "前年比" },
      deltaNotePeriod: function (wide, d) { return "📈 " + wide + "の変動（" + d + " 基準）"; },
      accumulating: function (start, ym) { return "データ蓄積中・集計開始: " + start + "（" + ym + "頃から表示予定）"; },
      periodLoadError: "期間データを読み込めませんでした。しばらくしてからもう一度お試しください。",
      deltaUpAria: function (n) { return "前週比 " + n + "位上昇"; },
      deltaDownAria: function (n) { return "前週比 " + n + "位下落"; },
      deltaSameAria: "前週比 順位変動なし",
      deltaNewAria: "前週比 新規ランクイン",
      fdeltaUpAria: function (n) { return "前週比 フォロワー " + n + "人増加"; },
      fdeltaDownAria: function (n) { return "前週比 フォロワー " + n + "人減少"; },
      fdeltaSameAria: "前週比 フォロワー変動なし",
      loading: "ランキングを読み込み中…",
      error: "ランキングデータを読み込めなかったよ。通信状況を確認して、もう一度試してね。",
      sortAria: "並び替え",
      tierMajor: "メジャー",
      tierUnderground: "地下",
      newsWhyUp: "急増アカウント自動保留・確認中",
      newsWhyDown: "急減アカウント自動保留・確認中",
      newsHotUp: "急上昇注目",
      newsHotDown: "急減確認中",
      newsUp: "🔺 急増",
      newsDown: "🔻 急減",
      newsMore: function (n) { return "ほか" + n + "名"; },
      newsUntil: function (d) { return "~" + d + "まで"; },
      newsGo: function (team) { return team + " チームプロフィールを見る"; },
      compChanged: "メンバー変動除く",
      compTitle: function (a, r, c) { return "メンバー変動 — 追加" + a + "人・除外" + r + "人は増減比較から除外（共通" + c + "人基準）"; },
      snsResult: function (n) { return "SNS合計 " + n + "組"; },
      snsResultDyn: function (shown, total, sel) { return exactNumber(total) + "組中 " + exactNumber(shown) + "組表示・" + sel + "基準"; },
      snsEmpty: "まだSNS合計を出せるチームがいません。",
      snsTotalAria: function (txt) { return "SNS合計 " + txt; },
      snsUncollected: "未収集",
      snsExcluded: "合計外",
      snsBadgeTitle: function (badge) { return "合計に含まれたSNS: " + badge; },
      snsResetAll: "4つ全部オン",
      snsResetXOnly: "Xだけ表示",
      snsMinOne: "1つ以上はオンにしてください。",
      snsResultDynMembers: function (shown, total, sel) { return "全" + exactNumber(total) + "人中 " + exactNumber(shown) + "人表示・" + sel + " 基準"; },
      snsEmptyMembers: "まだメンバーSNS合計を出せません。",
      snsResetAllMembers: "3つ全部オン",
      /* 2027-01-01 — メンバーランキング SNS 基準切替チップ（総合・X・Instagram・TikTok）＋カード内ミニ順位バッジ */
      memberViewTotal: "総合",
      memberNoteTotal: "X・Instagram・TikTokの実測値を合計した総合ランキングです。実測値のないSNSは合計から除きます。",
      memberNoteSingle: function (label) { return label + "の実測値があるメンバーだけをランキングに掲載します。未収集・未開設のメンバーは除きます。"; },
      memberNoteCombined: function (sel) { return "選んだSNS（" + sel + "）の実測値だけを合計して順位を計算します。未収集は合計外です。"; },
      platRankAria: function (label, rank) { return label + " 全体 " + rank + "位"; },
      platRankAriaTier: function (tier, label, rank) { return tier + " " + label + " " + rank + "位"; },
      originAll: "全体",
      originRank: function (prefix, rank) { return prefix + " #" + rank; },
      regionRankAria: function (rank) { return "地域 " + rank + "位"; },
      suffix: "万"
    }
  };

  /* tier: 전체 / 메이저 / 지하 필터 — 두 탭(멤버·그룹 합계)에 똑같이 걸리고,
   *       걸러진 목록 기준으로 순위(1, 2, 3…)를 다시 매긴다. data 의 tier 필드(major|underground)를 쓴다. */
  var state = { lang: "ko", tab: "members", tier: "all", region: "all", sort: "desc", data: null, search: "", team: "all", loaded: false, failed: false, searchTimer: null,
    period: "week", periodDeltas: null, periodActiveDate: "", periodError: false, periodReqId: 0, snapCache: {},
    sns: null, snsLoading: false, snsFailed: false,
    snsSel: { x: true, youtube: false, instagram: false, tiktok: false }, snsHintTimer: null,
    memberSns: null, memberSnsLoading: false, memberSnsFailed: false,
    msnsSel: { x: true, instagram: false, tiktok: false }, msnsHintTimer: null };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  /* 안내문의 어색한 줄바꿈 방지(2026-12-30 IMG_5556·IMG_5557) — 문장을 문구 단위로 nowrap span 으로
   * 감싸 `す。` 외톨이 줄바꿈과 `東 / 京` 분리를 막는다. 원문 문장은 data-ko/data-ja 속성에 그대로 둔다. */
  var NOTE_PHRASES = {
    "ℹ️ メジャー分類の基準は推しステ独自の基準で、今後見直す場合があります。": [
      "ℹ️ ", "メジャー分類の基準は", "推しステ独自の基準で、", "今後見直す場合があります。"
    ],
    "ℹ️ 地域はチームプロフィールの活動拠点表記に基づきます。（大阪・東京・名古屋・福岡以外はその他・未記載を含む）": [
      "ℹ️ ", "地域は", "チームプロフィールの", "活動拠点表記に", "基づきます。",
      "（大阪・", "東京・", "名古屋・", "福岡以外は", "その他・", "未記載を含む）"
    ],
    "ℹ️ 메이저 분류 기준은 오시스테 자체 기준이며 추후 보정될 수 있어요.": [
      "ℹ️", "메이저 분류 기준은", "오시스테 자체 기준이며", "추후 보정될 수 있어요."
    ],
    "ℹ️ 지역은 팀 프로필에 적힌 활동 거점 기준이에요. (오사카·도쿄·나고야·후쿠오카 외는 기타 · 미기재 포함)": [
      "ℹ️", "지역은", "팀 프로필에 적힌", "활동 거점 기준이에요.", "(오사카·도쿄·나고야·후쿠오카 외는", "기타 · 미기재 포함)"
    ],
    "選んだSNSの実測値だけを合計して順位を計算します。「未収集」は合計外です。": [
      "選んだSNSの", "実測値だけを", "合計して順位を", "計算します。", "「未収集」は", "合計外です。"
    ],
    "선택한 SNS 실측값만 더해 순위를 계산해요. '미수집'은 합계에서 빠져요.": [
      "선택한 SNS 실측값만", "더해 순위를 계산해요.", "'미수집'은 합계에서 빠져요."
    ]
  };
  function noteWrapHtml(text) {
    var parts = NOTE_PHRASES[text];
    if (!parts) return esc(text);
    // 한국어는 문구 사이가 띄어쓰기로 이어지므로 span 사이에 공백을 넣어 준다(일본어는 공백 없음).
    var sep = /[\uac00-\ud7a3]/.test(String(text || "")) ? " " : "";
    return parts.map(function (p) { return '<span class="rk-nb">' + esc(p) + "</span>"; }).join(sep);
  }
  function tr() { return STR[state.lang] || STR.ko; }
  function byId(id) { return document.getElementById(id); }
  function show(el) { if (el) el.hidden = false; }
  function hide(el) { if (el) el.hidden = true; }

  function currentLang() {
    var dl = document.documentElement.getAttribute("data-lang");
    if (dl === "ja" || dl === "ko") return dl;
    if (typeof window !== "undefined" && window.OshisteLang && window.OshisteLang.detect) {
      try { return window.OshisteLang.detect() === "ja" ? "ja" : "ko"; } catch (e) { /* ignore */ }
    }
    return "ko";
  }
  function queryParam(name) {
    try {
      var raw = (window.location.search || "").replace(/^\?/, "");
      if (!raw) return "";
      var parts = raw.split("&");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split("=");
        if (decodeURIComponent(kv[0] || "") === name) return decodeURIComponent((kv[1] || "").replace(/\+/g, " "));
      }
    } catch (e) { /* ignore */ }
    return "";
  }

  /* ---------- 숫자 표기: 12.3万 / 12.3만 / 123,456 ---------- */
  function exactNumber(n) {
    var v = Number(n);
    if (!isFinite(v)) return "—";
    return v.toLocaleString("en-US");
  }
  function compactNumber(n, lang) {
    var v = Number(n);
    if (!isFinite(v)) return "—";
    if (v < 10000) return exactNumber(v);
    var man = v / 10000;
    var text;
    if (man >= 100) text = Math.round(man).toLocaleString("en-US");
    else text = man.toFixed(1).replace(/\.0$/, "");
    return text + (lang === "ja" ? "万" : "만");
  }

  /* ---------- 오래됨(7일 이상) · 전체 / 메이저 / 지하 ---------- */
  var STALE_DAYS = 7;
  function isStale(checkedAtValue, nowMs) {
    var raw = String(checkedAtValue || "").trim();
    if (!raw) return false;
    var t = Date.parse(raw);
    if (isNaN(t)) return false;
    var now = typeof nowMs === "number" ? nowMs : Date.now();
    return (now - t) >= STALE_DAYS * 24 * 60 * 60 * 1000;
  }
  function tierOf(item) {
    // data 에 tier 가 없으면(예전 스냅샷) 지하로 본다 — 추측으로 메이저에 넣지 않는다.
    return (item && item.tier === "major") ? "major" : "underground";
  }
  function tierAllows(item) {
    if (state.tier === "all") return true;
    return tierOf(item) === state.tier;
  }
  /* 작은 메이저·지하 배지 — 행 오른쪽 그룹 칩 옆에 붙는다(아이콘 대신 짧은 텍스트). */
  function tierBadgeHtml(item) {
    var tier = tierOf(item);
    var major = tier === "major";
    var T = tr();
    var ko = major ? STR.ko.tierMajor : STR.ko.tierUnderground;
    var ja = major ? STR.ja.tierMajor : STR.ja.tierUnderground;
    return '<span class="rank-tier ' + tier + '" data-tier="' + tier + '" data-ko="' + esc(ko) + '" data-ja="' + esc(ja) + '">' +
      esc(major ? T.tierMajor : T.tierUnderground) + "</span>";
  }

  /* ---------- 지역(활동 거점) : 전체 / 오사카 / 도쿄 / 나고야 / 후쿠오카 / 기타 ---------- */
  var REGION_KEYS = ["osaka", "tokyo", "nagoya", "fukuoka", "other"];
  function regionOf(item) {
    var r = item && item.region;
    return REGION_KEYS.indexOf(r) >= 0 ? r : "unknown";
  }
  function regionAllows(item) {
    if (state.region === "all") return true;
    var r = regionOf(item);
    // '기타' 칩은 활동 거점이 기재된 '그 외' 지역과 미기재(unknown)를 함께 보여 준다.
    if (state.region === "other") return r === "other" || r === "unknown";
    return r === state.region;
  }

  /* ---------- 언어 ---------- */
  function applyStaticCopy() {
    var lang = state.lang;
    var T = tr();
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);
    document.querySelectorAll("[data-ko][data-ja]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
    // 분류·지역 안내문은 문구 단위 nowrap 으로 다시 그려 어색한 줄바꿈(す。/東·京)을 막는다.
    document.querySelectorAll(".rk-tier-note[data-ko][data-ja]").forEach(function (el) {
      el.innerHTML = noteWrapHtml(el.getAttribute(lang === "ja" ? "data-ja" : "data-ko"));
    });
    document.querySelectorAll(".rk-panel-note[data-ko][data-ja]").forEach(function (el) {
      el.innerHTML = noteWrapHtml(el.getAttribute(lang === "ja" ? "data-ja" : "data-ko"));
    });
    document.querySelectorAll("img[data-alt-ko][data-alt-ja]").forEach(function (el) {
      el.setAttribute("alt", el.getAttribute(lang === "ja" ? "data-alt-ja" : "data-alt-ko"));
    });
    document.querySelectorAll("[data-aria-ko][data-aria-ja]").forEach(function (el) {
      el.setAttribute("aria-label", el.getAttribute(lang === "ja" ? "data-aria-ja" : "data-aria-ko"));
    });
    document.title = T.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", T.metaDesc);
    document.querySelectorAll('meta[property="og:title"], meta[name="twitter:title"]').forEach(function (m) { m.setAttribute("content", T.docTitle); });
    document.querySelectorAll('meta[property="og:description"], meta[name="twitter:description"]').forEach(function (m) { m.setAttribute("content", T.metaDesc); });

    var lt = byId("lang-toggle");
    if (lt) {
      lt.textContent = lang === "ja" ? "KO" : "JA";
      lt.setAttribute("aria-label", T.ariaLang);
    }
    var search = byId("rk-search");
    if (search) {
      search.setAttribute("placeholder", T.searchPh);
      search.setAttribute("aria-label", T.searchAria);
    }
    var sel = byId("rk-team-filter");
    if (sel) sel.setAttribute("aria-label", T.filterAria);
    var sortSel = byId("rk-sort");
    if (sortSel) sortSel.setAttribute("aria-label", T.sortAria);
    var tabs = byId("rk-panel-members") && byId("rk-panel-members").parentNode.querySelector(".rk-tabs");
    if (tabs) tabs.setAttribute("aria-label", T.tabAria);
    var loading = byId("loading");
    if (loading) loading.textContent = T.loading;
    var errP = byId("load-error") && byId("load-error").querySelector("p");
    if (errP) errP.textContent = T.error;
    var errBtn = byId("retry-btn");
    if (errBtn) errBtn.textContent = lang === "ja" ? "もう一度試す" : "다시 시도";
    var emptyM = byId("rk-member-empty");
    if (emptyM) emptyM.textContent = T.noMembers;
    var emptyT = byId("rk-team-empty");
    if (emptyT) emptyT.textContent = T.noTeams;
    syncSnsPlatChips();
    syncMemberSnsPlatChips();
  }

  function updateDynamicCopy() {
    var T = tr();
    var doc = state.data;
    if (!doc) return;
    var label = doc.checkedAtLabel || doc.checkedAt || "—";
    var asof = byId("rk-asof");
    if (asof) asof.textContent = T.asof(label);
    var stale = byId("rk-stale-badge");
    if (stale) stale.hidden = !isStale(doc.checkedAtLatest || doc.checkedAt, Date.now());
    // 상단 상태 안내 — 사실만: 기준 시각(YYYY-MM-DD HH:MM JST) · 실제 게재 인원(uniqueMembers = 카드의 '등재 멤버')
    // 수집 원본 수(collected: 중복·제외 포함)나 전체 프로필 수(totalMembers)는 카드 인원과 달라 보여
    // 버그처럼 보이므로 배너에는 쓰지 않는다. 진행 중 문구 없이 짧게 1~2줄로 끝낸다.
    var banner = byId("ranking-status-banner");
    if (banner) {
      if (doc.isSample) {
        banner.textContent = T.sample;
      } else {
        var cov = doc.coverage || {};
        var counts = doc.counts || {};
        var shown = (cov.uniqueMembers !== undefined && cov.uniqueMembers !== null)
          ? cov.uniqueMembers
          : ((counts.members !== undefined && counts.members !== null) ? counts.members : (doc.members || []).length);
        banner.textContent = T.statusDone(label, Number(shown) || 0);
      }
    }
    var resM = byId("rk-member-result");
    if (resM) {
      if (memberIsXOnly()) {
        var totalM = (doc.members || []).length;
        resM.textContent = T.result(filteredMembers().length, totalM);
      } else {
        resM.textContent = memberSnsResultText();
      }
    }
    // #118129 — IG/TT 를 켜면 멤버 SNS 안내문 1줄을 보여 주고, X 단독이면 숨긴다.
    var memberSnsNote = byId("rk-member-sns-note");
    if (memberSnsNote) memberSnsNote.hidden = memberIsXOnly();
    var resT = byId("rk-team-result");
    if (resT) resT.textContent = groupResultText();
    // 📈 등락 안내 한 줄 — 기간 탭(주/월/분기/반년/연도)에 따라 문구가 바뀐다.
    // 기간 스냅샷이 아직 없으면 숫자를 지어내지 않고 「데이터 축적 중」 컴팩트 안내만 보여 준다.
    // 그룹 랭킹에서 YT/IG/TT 를 켜면 기간 증감 정보가 없으므로 기간 탭·등락 안내를 숨긴다.
    var deltaNote = byId("rk-delta-note");
    if (deltaNote) {
      if (!periodControlsVisible()) {
        deltaNote.hidden = true;
      } else {
        var note = deltaNoteState(doc);
        deltaNote.hidden = !!note.hidden;
        deltaNote.textContent = note.text;
        if (deltaNote.classList) deltaNote.classList.toggle("is-pending", !!note.pending);
      }
    }
    renderNewsBanner();
  }

  /* ---------- 📰 최상단 급변 뉴스 배너 (data.quarantine + data.members → 자동 표시·자동 숨김) ----------
   * 2026-12-30 세나님 지시 #114296·#114310·#114322·#114380 — "다음 업데이트까지" 뉴스 배너.
   * 2026-12-30 #114811 확정 — 배너 「표시 전용」 임계값을 ±20% → ±10% 로 넓혔다(랭킹 자동 보류/quarantine 기준은 그대로).
   * 노이즈 규칙(3관문 AND): ① 직전 팔로워 prev >= 100  ② |증감| >= 100명  ③ |증감률| >= 10%
   *   → 1→2(+100%) 같은 소수 계정, 467→524(+12.2%·+57명) 같은 소액 변동은 뺀다.
   * 후보 = 격리(quarantine) + 랭킹에 정상 등재된 멤버(members) — 같은 handle 은 격리 쪽을 우선하고 한 번만 센다.
   * 라벨: 격리 항목만 「급증/급감 계정 자동 보류 확인 중」, 정상 등재 멤버는 「급상승 화제/급감 확인 중」.
   * 정렬: |deltaPct| 큰 순 → 동률이면 |delta| 큰 순. 표시는 최대 10명, 나머지는 '외 N명'/'ほかN名'.
   * 후보가 0건이거나 표시 기간(집계 시점 + 7일)이 지나면 숨긴다. */
  var NEWS_MAX = 10;
  var NEWS_MIN_PREV = 100;
  var NEWS_MIN_DELTA = 100;
  var NEWS_MIN_PCT = 0.10;
  var NEWS_VALID_MS = 7 * 24 * 60 * 60 * 1000;

  function newsDelta(q) {
    if (!q) return NaN;
    if (q.delta !== null && q.delta !== undefined && isFinite(Number(q.delta))) return Number(q.delta);
    var prev = Number(q.previous), cur = Number(q.current);
    return (isFinite(prev) && isFinite(cur)) ? cur - prev : NaN;
  }
  function newsPct(q) {
    if (!q) return NaN;
    if (q.deltaPct !== null && q.deltaPct !== undefined && isFinite(Number(q.deltaPct))) return Number(q.deltaPct);
    var prev = Number(q.previous), delta = newsDelta(q);
    if (!isFinite(prev) || prev === 0 || !isFinite(delta)) return NaN;
    return delta / prev;
  }
  function isNewsWorthy(q) {
    var prev = Number(q && q.previous);
    var delta = newsDelta(q), pct = newsPct(q);
    if (!isFinite(prev) || !isFinite(delta) || !isFinite(pct)) return false;
    return prev >= NEWS_MIN_PREV && Math.abs(delta) >= NEWS_MIN_DELTA && Math.abs(pct) >= NEWS_MIN_PCT;
  }
  /* 후보 식별 키 — handle 우선, 없으면 팀+이름. 같은 계정을 두 번 세지 않기 위한 것(표시 전용). */
  function newsKeyOf(q) {
    var h = String((q && q.handle) || "").trim().toLowerCase().replace(/^@/, "");
    if (h) return "h:" + h;
    var n = String((q && q.team) || "") + "|" + String((q && q.name) || "");
    return (n === "|") ? "" : "n:" + n;
  }
  /* 랭킹에 정상 등재된 멤버(data.members)의 전주 대비 증감을 배너 후보로 바꾼다.
   * followersDelta = 지금 - 직전 → previous = followers - followersDelta. isNew·증감 없음은 후보에서 뺀다. */
  function memberNewsCandidates(doc) {
    var out = [];
    var members = (doc && Array.isArray(doc.members)) ? doc.members : [];
    members.forEach(function (m) {
      if (!m || m.isNew === true) return;
      if (m.followersDelta === null || m.followersDelta === undefined) return;
      var cur = Number(m.followers), delta = Number(m.followersDelta);
      if (!isFinite(cur) || !isFinite(delta)) return;
      var prev = cur - delta;
      out.push({
        handle: m.handle || "", name: m.name || "", nameKo: m.nameKo || "",
        team: m.team || "", teamKey: m.teamKey || "",
        previous: prev, current: cur, delta: delta, deltaPct: prev > 0 ? delta / prev : NaN,
        source: "members", quarantined: false
      });
    });
    return out;
  }
  /* 배너 후보 = 격리(quarantine) + 정상 랭킹(members). handle 이 겹치면 격리 쪽만 남긴다. */
  function newsCandidates(doc) {
    var raw = (doc && Array.isArray(doc.quarantine)) ? doc.quarantine : [];
    var seen = {};
    var out = [];
    function add(q, quarantined) {
      if (!q || typeof q !== "object") return;
      var key = newsKeyOf(q);
      if (key) { if (seen[key]) return; seen[key] = true; }
      var item = {};
      for (var k in q) { if (Object.prototype.hasOwnProperty.call(q, k)) item[k] = q[k]; }
      item.source = quarantined ? "quarantine" : "members";
      item.quarantined = !!quarantined;
      out.push(item);
    }
    raw.forEach(function (q) { add(q, true); });
    memberNewsCandidates(doc).forEach(function (q) { add(q, false); });
    return out;
  }
  function quarantineNews(doc) {
    var items = newsCandidates(doc).filter(isNewsWorthy);
    items.sort(function (a, b) {
      var pa = Math.abs(newsPct(a)), pb = Math.abs(newsPct(b));
      if (pb !== pa) return pb - pa;
      var da = Math.abs(newsDelta(a)), db = Math.abs(newsDelta(b));
      if (db !== da) return db - da;
      return String(a.handle || "").localeCompare(String(b.handle || ""));
    });
    var shown = items.slice(0, NEWS_MAX);
    return { shown: shown, total: items.length, hidden: Math.max(0, items.length - shown.length) };
  }
  function newsValidUntil(doc) {
    var raw = String((doc && (doc.checkedAtLatest || doc.checkedAt)) || "").trim();
    if (!raw) return null;
    var t = Date.parse(raw);
    return isNaN(t) ? null : (t + NEWS_VALID_MS);
  }
  function jstDateText(ms) {
    var d = new Date(ms + 9 * 60 * 60 * 1000);
    function pad(n) { return (n < 10 ? "0" : "") + n; }
    return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate());
  }
  function newsPctText(pct) {
    var p = Math.abs(Number(pct) * 100).toFixed(1);
    return (Number(pct) < 0 ? "-" : "+") + p + "%";
  }
  /* 증감 숫자 표기 — 2026-12-30 세나님 지시 #115013 「늘어난 숫자도 적어줘 %도 물론이지만」.
   *  +2,959 / -300  · 천단위 콤마 · 하락은 - */
  function newsDeltaText(delta) {
    var n = Number(delta);
    if (!isFinite(n)) return "";
    return (n < 0 ? "-" : "+") + exactNumber(Math.abs(n));
  }
  /* 급변 배너 행 → 해당 팀 프로필 모달(팀 카드). 2026-12-30 세나님 지시 #114765·#114768·#114770 —
   * 기존 idol-stay.html?team=… 페이지 이동 대신, 랭킹의 팀·멤버 행 클릭과 «완전히 같은» 팀 카드 모달
   * (동일한 [data-team-card] 위임 핸들러 → window.OshisteTeamCard.open)을 이 페이지에서 바로 연다.
   * 팀이 매칭되지 않는 예외 항목에만 기존 @handle X 프로필 링크, handle 도 없으면 비클릭 폴백.
   * newsTeamHref 는 예전 「관련 공연」 URL(브라우저 밖 호환용)로만 남겨 둔다. */
  function newsTeamName(q) {
    return String((q && (q.team || q.teamKey)) || "").trim();
  }
  function newsTeamHref(q, lang) {
    var team = newsTeamName(q);
    if (!team) return "";
    var href = "idol-stay.html?team=" + encodeURIComponent(team);
    if (lang === "ja") href += "&lang=ja";
    return href;
  }
  /* 격리(급변 가드 보류) 항목인가 — 이 항목에만 「자동 보류 확인 중」 라벨을 붙인다. 정상 랭킹 멤버는 「급상승 화제」. */
  function isQuarantinedNews(q) {
    return !!(q && (q.quarantined === true || q.source === "quarantine" || q.reason === "sudden_change_guard"));
  }
  function newsItemHtml(q, T, lang) {
    lang = lang || (T === STR.ja ? "ja" : "ko");
    var who = (q.team ? q.team + " " : "") + (q.name || "") + (q.handle ? " (" + "@" + q.handle + ")" : "");
    // #115013 — 증감 숫자와 % 를 함께: 18,146 → 21,105 (+2,959 / +16.3%) · 하락은 (-300 / -30.0%)
    var nums = exactNumber(Number(q.previous)) + " → " + exactNumber(Number(q.current)) +
      " (" + newsDeltaText(newsDelta(q)) + " / " + newsPctText(newsPct(q)) + ")";
    var up = newsDelta(q) >= 0;
    var dir = up ? "up" : "down";
    var held = isQuarantinedNews(q);
    var whyText = up ? (held ? T.newsWhyUp : T.newsHotUp) : (held ? T.newsWhyDown : T.newsHotDown);
    var inner =
      '<span class="rk-news-dir ' + dir + '">' + esc(up ? T.newsUp : T.newsDown) + "</span>" +
      '<span class="rk-news-name">' + esc(who) + "</span>" +
      '<span class="rk-news-num">' + esc(nums) + "</span>" +
      '<span class="rk-news-why">' + esc(whyText) + "</span>";
    var team = newsTeamName(q);
    if (team) {
      var aria = T.newsGo ? T.newsGo(team) : team;
      var handleForFallback = String((q && q.handle) || "").trim().replace(/^@/, "");
      return '<li class="rk-news-item ' + dir + '" data-dir="' + dir + '">' +
        '<button type="button" class="rk-news-link rk-news-team" data-team-card="' + esc(team) + '"' +
        (handleForFallback ? ' data-x-fallback="' + esc("https://x.com/" + handleForFallback) + '"' : "") +
        ' aria-haspopup="dialog" aria-label="' + esc(aria) + '">' + inner +
        '<span class="rk-news-go" aria-hidden="true">›</span></button></li>';
    }
    var handle = String((q && q.handle) || "").trim().replace(/^@/, "");
    if (handle) {
      return '<li class="rk-news-item ' + dir + '" data-dir="' + dir + '">' +
        '<a class="rk-news-link" href="' + esc("https://x.com/" + handle) + '" target="_blank" rel="noopener noreferrer">' + inner +
        '<span class="rk-news-go" aria-hidden="true">↗</span></a></li>';
    }
    return '<li class="rk-news-item ' + dir + '" data-dir="' + dir + '"><div class="rk-news-plain">' + inner + "</div></li>";
  }
  function renderNewsBanner(nowMs) {
    var box = byId("rk-news-banner");
    if (!box) return;
    var doc = state.data;
    var T = tr();
    var news = doc ? quarantineNews(doc) : { shown: [], total: 0, hidden: 0 };
    var until = newsValidUntil(doc);
    var now = (typeof nowMs === "number") ? nowMs : Date.now();
    var expired = until !== null && now > until;
    var list = byId("rk-news-list");
    var more = byId("rk-news-more");
    var untilEl = byId("rk-news-until");
    var periodEl = byId("rk-news-period");
    if (!doc || doc.isSample || !news.shown.length || expired) {
      box.hidden = true;
      if (list) list.innerHTML = "";
      if (more) { more.hidden = true; more.textContent = ""; }
      if (untilEl) untilEl.textContent = "";
      if (periodEl) { periodEl.hidden = true; periodEl.textContent = ""; }
      return;
    }
    if (list) list.innerHTML = news.shown.map(function (q) { return newsItemHtml(q, T, state.lang); }).join("");
    if (more) {
      more.hidden = news.hidden <= 0;
      more.textContent = news.hidden > 0 ? T.newsMore(news.hidden) : "";
    }
    if (untilEl) untilEl.textContent = until !== null ? T.newsUntil(jstDateText(until)) : "";
    // #114941 — 배너 안에 실제 비교 기간(comparedTo → asOf)을 동적으로: '12/28 → 12/30 00:06 기준' / '12/28〜12/30 00:06 比較'
    if (periodEl) {
      var range = comparisonRange(doc, state.lang);
      periodEl.textContent = range ? T.newsPeriod(range) : "";
      periodEl.hidden = !range;
    }
    box.hidden = false;
  }

  function visibleTeams() {
    return (state.data && state.data.teams ? state.data.teams : []).filter(function (t) {
      if (t.followersSum === null || t.followersSum === undefined || !isFinite(Number(t.followersSum))) return false;
      return tierAllows(t) && regionAllows(t);
    });
  }

  /* 🌐 SNS 합계 — 선택한 플랫폼(멀티 토글 칩) 중 실측값(>0)만 더한다. 기본 선택은 X만(#117365). */
  function snsPlatValue(t, key) {
    if (!t) return null;
    var v = t[key];
    if (v === null || v === undefined) return null;
    var n = Number(v);
    return (isFinite(n) && n > 0) ? n : null;
  }
  function snsSelKeys(sel) {
    var map = sel || state.snsSel;
    return SNS_PLAT_KEYS.filter(function (k) { return !!map[k]; });
  }
  function snsSelectedKeys() { return snsSelKeys(); }
  function snsIsAllSelected() { return snsSelectedKeys().length === SNS_PLAT_KEYS.length; }
  /* 2026-12-30 #117724·#117732 — `👥 그룹 랭킹` 통합 탭: 선택이 X 단독일 때는 기존 그룹 합계 보드
   * (증감 ▲/▼ · 구성 변경 제외 · 멤버 수 · 공식 X), 그 밖(YT/IG/TT 를 하나 이상 켬)에는 SNS 합계 보드를 쓴다. */
  function groupIsXOnly() {
    var keys = snsSelectedKeys();
    return keys.length === 1 && keys[0] === "x";
  }
  /* 탭 값 호환 — 기존 `?tab=sns` · `#sns` · `#rk-panel-sns` · `#rk-panel-groups` 링크는 통합된 `teams`(그룹 랭킹) 탭으로 연다. */
  function normalizeTab(tab) {
    var t = String(tab == null ? "" : tab).trim().toLowerCase().replace(/^#/, "");
    if (!t) return "";
    if (t === "members" || t === "member" || t === "rk-panel-members" || t === "rk-tab-members") return "members";
    if (t === "teams" || t === "team" || t === "groups" || t === "group" || t === "sns" ||
        t === "rk-panel-teams" || t === "rk-panel-sns" || t === "rk-panel-groups" ||
        t === "rk-tab-teams" || t === "rk-tab-sns") return "teams";
    return "";
  }
  /* 🌐 직행 링크 파라미터 (2026-12-30 #117937) — `?tab=sns` · `#sns` 로 들어오면 그룹 랭킹(teams) 탭을
   *  4개 SNS(X·YouTube·Instagram·TikTok) 전부 ON 으로 연다(12/31 X 게시물용 링크).
   *  `?tab=teams&sns=all` · `?sns=x,yt,ig,tt` 같은 쿼리도 지원 — 잘못된 `sns` 값은 기본 X 단독 폴백,
   *  파라미터가 없는 일반 접속은 기존 그대로 기본 X 단독 ON 이다. */
  var SNS_PARAM_ALIAS = {
    x: "x", twitter: "x",
    yt: "youtube", youtube: "youtube",
    ig: "instagram", instagram: "instagram",
    tt: "tiktok", tiktok: "tiktok"
  };
  function isSnsTabAlias(raw) {
    var t = String(raw == null ? "" : raw).trim().toLowerCase().replace(/^#/, "");
    return t === "sns" || t === "rk-panel-sns" || t === "rk-tab-sns";
  }
  /* "all" · "4" · "4개" → 4개 전부 / "x,yt,ig,tt" · "tiktok" · "X+IG" → 그 플랫폼들(키 순서는 SNS_PLAT_KEYS).
   *  비었거나 아는 플랫폼이 하나도 없으면 null(→ 기본 X 단독 폴백). */
  function parseSnsParam(raw) {
    var s = String(raw == null ? "" : raw).trim().toLowerCase();
    if (!s) return null;
    if (s === "all" || s === "4" || s === "all4" || s === "4개") return SNS_PLAT_KEYS.slice();
    var out = [];
    s.split(/[,\s+]+/).forEach(function (part) {
      var k = SNS_PARAM_ALIAS[part];
      if (k && out.indexOf(k) < 0) out.push(k);
    });
    if (!out.length) return null;
    return SNS_PLAT_KEYS.filter(function (k) { return out.indexOf(k) >= 0; });
  }
  /* 선택한 플랫폼마다 실측값(>0, null 제외)이 있으면 더한다. 하나도 없으면 null(표시 제외). */
  function snsSelectedTotal(t) {
    var keys = snsSelectedKeys(), sum = 0, n = 0;
    for (var i = 0; i < keys.length; i++) {
      var v = snsPlatValue(t, keys[i]);
      if (v !== null) { sum += v; n++; }
    }
    return n > 0 ? sum : null;
  }
  /* 카운트 라벨용 선택 이름 — 1개면 전체 이름(TikTok) · 2개 이상은 약칭(X+IG). */
  function snsSelectionLabel() {
    var keys = snsSelectedKeys();
    if (keys.length === 1) return SNS_PLAT_LABEL[keys[0]];
    return keys.map(function (k) { return SNS_PLAT_SHORT[k]; }).join("+");
  }
  /* 팀 배지 = 선택한 플랫폼 중 이 팀이 실제로 가진(실측값 있는) SNS 조합. */
  function snsSelectedBadge(t) {
    var parts = [];
    SNS_PLAT_KEYS.forEach(function (k) {
      if (state.snsSel[k] && snsPlatValue(t, k) !== null) parts.push(SNS_PLAT_SHORT[k]);
    });
    return parts.join("+");
  }
  /* 선택한 플랫폼에 실측값이 1개 이상 있는 팀만 후보. */
  function snsAllSelectedTeams() {
    return (state.sns && Array.isArray(state.sns.teams) ? state.sns.teams : []).filter(function (t) {
      return snsSelectedTotal(t) !== null;
    });
  }
  /* 🌐 SNS 합계 팀 목록 — tier·지역 필터를 X 랭킹과 똑같이 건다. */
  function visibleSnsTeams() {
    return snsAllSelectedTeams().filter(function (t) {
      return tierAllows(t) && regionAllows(t);
    });
  }
  function snsCompare(a, b, dir) {
    var d = (Number(snsSelectedTotal(a)) - Number(snsSelectedTotal(b))) * dir;
    if (d) return d;
    return (a.rank || 0) - (b.rank || 0);
  }
  function snsResultText(shown) {
    var T = tr();
    var total = (state.sns && Array.isArray(state.sns.teams)) ? state.sns.teams.length : 0;
    return T.snsResultDyn(shown, total, snsSelectionLabel());
  }

  /* ---------- 데이터 ---------- */
  function filteredMembers() {
    var doc = state.data;
    if (!doc) return [];
    var list = doc.members || [];
    var team = state.team;
    var terms = state.search.toLowerCase().split(/\s+/).filter(Boolean);
    return list.filter(function (m) {
      // followers 가 null/숫자 아님인 계정은 0으로 바꾸지 않고 랭킹에서 뺀다(protected·suspended·not_found 포함).
      if (m.followers === null || m.followers === undefined || !isFinite(Number(m.followers))) return false;
      if (!tierAllows(m)) return false;
      if (!regionAllows(m)) return false;
      if (team !== "all" && m.teamKey !== team) return false;
      if (!terms.length) return true;
      var hay = [m.name, m.nameKo, m.handle, "@" + m.handle, m.team].join(" ").toLowerCase();
      for (var i = 0; i < terms.length; i++) {
        if (hay.indexOf(terms[i]) < 0) return false;
      }
      return true;
    });
  }

  function displayName(m) {
    if (state.lang === "ja") return m.name || m.nameKo || "";
    return m.nameKo || m.name || "";
  }

  function avatarHtml(photo, fallbackText, name, cls) {
    var c = "rank-ava" + (cls ? " " + cls : "");
    var initial = String(fallbackText || name || "?").trim().charAt(0) || "?";
    if (photo) {
      return '<span class="' + c + '"><img src="' + esc(photo) + '" alt="' + esc(name) + '" loading="lazy" decoding="async" width="46" height="46"></span>';
    }
    return '<span class="' + c + '"><span class="rank-ava-fallback" aria-hidden="true">' + esc(initial) + '</span></span>';
  }

  function rankNoHtml(rank, extra) {
    var cls = "rank-no";
    if (extra) cls += " " + extra;
    if (rank === 1) cls += " top1";
    else if (rank === 2) cls += " top2";
    else if (rank === 3) cls += " top3";
    return '<span class="' + cls + '" aria-hidden="true">' + esc(rank) + "</span>";
  }

  function figureHtml(followers, label, item) {
    var fdelta = followersDeltaHtml(item, comparedTo(), state.lang);
    return '<div class="rank-figure" title="' + esc(exactNumber(followers)) + '" aria-label="' + esc(label) + '">' +
      '<span class="rank-count">' + esc(compactNumber(followers, state.lang)) + "</span>" +
      '<span class="rank-exact">' + esc(exactNumber(followers)) + "</span>" +
      (fdelta || "") + "</div>";
  }

  /* ---------- 📈 전주 대비 등락 (comparedTo 가 있을 때만 — 없으면 아무 화살표도 그리지 않는다) ---------- */
  function comparedTo() {
    if (state.period !== "week") return state.periodActiveDate || "";
    return (state.data && state.data.comparedTo) ? String(state.data.comparedTo) : "";
  }

  /* ---------- 🗓 비교 기간 표기 (2026-12-30 #114941) ----------
   * 실제 비교 간격이 6일 미만(예: 12/28 → 12/30, 이틀)일 때는 「전주 대비 / 前週比」라고 말하지 않는다.
   * 스냅샷의 comparedTo(기준일)와 문서의 집계 시점(checkedAtLabel — 예 '2026-12-30 00:06 JST')을
   * 합쳐 실제 비교 기간 '12/28 → 12/30 00:06' / '12/28〜12/30 00:06' 을 그대로 보여 준다.
   * 6일 이상 쌓이면 기존 「전주 대비 등락」 문구로 자동 복귀한다. */
  var HONEST_WEEK_MIN_DAYS = 6;
  function shortMonthDay(ymd) {
    var m = YMD_RE.exec(String(ymd || "").trim());
    return m ? m[2] + "/" + m[3] : "";
  }
  function shortDateTime(value) {
    var m = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(String(value || "").trim());
    if (!m) return "";
    return m[2] + "/" + m[3] + (m[4] ? " " + m[4] + ":" + m[5] : "");
  }
  function asOfValue(doc) {
    return String((doc && (doc.checkedAtLabel || doc.checkedAtLatest || doc.checkedAt)) || "").trim();
  }
  function comparisonRange(doc, lang) {
    if (!doc) return "";
    var from = shortMonthDay(doc.comparedTo);
    var to = shortDateTime(asOfValue(doc));
    if (!from || !to) return "";
    var sep = ((lang || state.lang) === "ja") ? "〜" : " → ";
    return from + sep + to;
  }
  function periodSpanDays(doc) {
    var from = parseYmd(doc && doc.comparedTo);
    var to = parseYmd(doc && doc.checkedAt);
    if (from === null || to === null) return null;
    return Math.round((to - from) / 86400000);
  }

  /* ---------- 📅 증감 기간 탭 (주 / 월 / 분기 / 반년 / 연도) ----------
   * 스냅샷 JSON(data/follower_snapshots/<YYYY-MM-DD>.json)에는 tier 가 없는 2026-12-28 최초 스냅샷이 있다.
   * sync_member_followers.py 의 SNAPSHOT_TIER_HINTS 와 같은 보완표로 그날 tier 를 복원해 tierRankDelta 를 다시 매긴다. */
  var SNAPSHOT_TIER_HINTS = {
    "2026-12-28": {
      members: {
        suganami_mirei: "major", "13mizuki_5": "underground", uta__0624: "underground", ufk_yeshappy: "underground",
        jiemei_tsumugi: "underground", bavorock0223: "underground", ikuro9: "underground",
        yamaga_jr_gong: "underground", arisa_rabbitbit: "underground", sugoigasuto: "underground",
        kousukeusemusic: "underground", boasenpai: "underground", mby_ruru_: "underground",
        momose_sena: "underground", tsi_999: "underground", livreal_fuyumu: "underground",
        more_mio_m: "underground", buchi_sugoi_usa: "underground", mby_mei: "underground",
        mint_icenuts: "underground", yokoyama_hiyori: "underground", asagiri_s2: "underground",
        ic_usagi: "underground", lilia_hns: "underground", melnoir_nana: "underground"
      },
      teams: {
        "朝練ガールズ": "underground", "すごいバンド名にしたかった": "underground", "哲誠": "underground"
      }
    }
  };

  function periodDef(key) {
    for (var i = 0; i < PERIODS.length; i++) if (PERIODS[i].key === key) return PERIODS[i];
    return PERIODS[0];
  }
  function periodLabel(key, lang) {
    var T = STR[lang] || STR.ko;
    return (T.periods && T.periods[key]) || key;
  }
  function parseYmd(value) {
    var m = YMD_RE.exec(String(value || "").trim());
    if (!m) return null;
    return Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  }
  function ymdFromMs(ms) {
    var d = new Date(ms);
    function pad(n) { return (n < 10 ? "0" : "") + n; }
    return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate());
  }
  function addDaysYmd(ymd, days) {
    var t = parseYmd(ymd);
    if (t === null) return "";
    return ymdFromMs(t + Number(days || 0) * 24 * 60 * 60 * 1000);
  }
  function memberKeyOf(m) {
    return String((m && m.handle) || "").trim().toLowerCase().replace(/^@/, "");
  }
  function teamKeyOf(t) {
    return String((t && t.teamKey) || "").trim();
  }
  function validTier(value) {
    return (value === "major" || value === "underground") ? value : "";
  }

  /* 문서에 노출된 스냅샷 날짜 목록(availableSnapshots + comparedTo/prevSnapshot) — 오름차순·중복 제거. */
  function availableSnapshotDates(doc) {
    var out = [];
    function add(d) {
      d = String(d || "").trim();
      if (YMD_RE.test(d) && out.indexOf(d) < 0) out.push(d);
    }
    if (doc) {
      (Array.isArray(doc.availableSnapshots) ? doc.availableSnapshots : []).forEach(add);
      add(doc.comparedTo);
      add(doc.prevSnapshot);
    }
    out.sort();
    return out;
  }
  function accumulationStart(doc) {
    if (!doc) return "";
    var dates = availableSnapshotDates(doc);
    return dates.length ? dates[0] : String(doc.checkedAt || "").trim();
  }
  /* 기간별 비교 대상 스냅샷 날짜 — 없으면 ""(숫자를 지어내지 않는다).
   *  - 주: 문서의 comparedTo(기본값 = 가장 가까운 과거 스냅샷)
   *  - 월/분기/반년/연도: 기준일 - 기간일 이전(<=)의 스냅샷 중 가장 최근 날짜. */
  function pickSnapshotDate(doc, periodKey) {
    if (!doc) return "";
    var today = String(doc.checkedAt || "").trim();
    if (periodKey === "week") {
      var cmp = String(doc.comparedTo || "").trim();
      return (YMD_RE.test(cmp) && (!today || cmp < today)) ? cmp : "";
    }
    if (!periodDef(periodKey) || PERIOD_KEYS.indexOf(periodKey) < 0) return "";
    if (!YMD_RE.test(today)) return "";
    var target = addDaysYmd(today, -periodDef(periodKey).days);
    var dates = availableSnapshotDates(doc).filter(function (d) { return d < today && d <= target; });
    return dates.length ? dates[dates.length - 1] : "";
  }
  /* 기간 스냅샷이 아직 없을 때 「약 YYYY-MM부터 표시 예정」 — 최초 스냅샷 날짜 + 기간일. */
  function expectedAvailableMonth(doc, periodKey) {
    var P = periodDef(periodKey);
    var start = accumulationStart(doc);
    if (!start) return "";
    var ready = addDaysYmd(start, P.days);
    return ready ? ready.slice(0, 7) : "";
  }

  function tierRankMap(items, keyOf, tierOfFn) {
    var sorted = items.slice().sort(function (a, b) {
      return (Number(a && a.rank) || 0) - (Number(b && b.rank) || 0);
    });
    var counters = { major: 0, underground: 0 };
    var out = {};
    sorted.forEach(function (it) {
      var k = keyOf(it), t = tierOfFn(it);
      if (!k || !t) return;
      counters[t] += 1;
      out[k] = counters[t];
    });
    return out;
  }
  function snapshotTierRankMap(entries, hintMap, currTierMap) {
    var list = [];
    Object.keys(entries || {}).forEach(function (k) { list.push({ key: k, rec: entries[k] }); });
    list.sort(function (a, b) { return (Number(a.rec && a.rec.rank) || 0) - (Number(b.rec && b.rec.rank) || 0); });
    var counters = { major: 0, underground: 0 };
    var out = {};
    list.forEach(function (x) {
      var rec = x.rec;
      if (!rec || typeof rec !== "object") return;
      var t = validTier(rec.tier) || (hintMap && hintMap[x.key]) || currTierMap[x.key] || "";
      if (!t) return;
      counters[t] += 1;
      out[x.key] = counters[t];
    });
    return out;
  }
  function isIntegerNumber(v) {
    return typeof v === "number" && isFinite(v);
  }

  /* 현재 문서 + 기간 스냅샷 → 멤버·팀별 {rankDelta, followersDelta, tierRankDelta, isNew} 재계산.
   * rankDelta = 지난 순위 - 지금 순위 (양수 = 상승 ▲), followersDelta = 지금 - 지난 (팀은 followersSum).
   * 스냅샷에 없는 멤버·팀은 isNew=true(비교값 없음). */
  function computePeriodDeltas(doc, snap, snapshotDate) {
    var result = { date: String(snapshotDate || ""), members: {}, teams: {} };
    if (!doc || !snap) return result;
    var dateKey = String(snapshotDate || snap.date || "").trim();
    var hints = SNAPSHOT_TIER_HINTS[dateKey] || {};
    var snapMembers = (snap.members && typeof snap.members === "object") ? snap.members : {};
    var snapTeams = (snap.teams && typeof snap.teams === "object") ? snap.teams : {};
    var members = Array.isArray(doc.members) ? doc.members : [];
    var teams = Array.isArray(doc.teams) ? doc.teams : [];

    var currMemberTier = {};
    members.forEach(function (m) { var k = memberKeyOf(m); if (k) currMemberTier[k] = validTier(m.tier) || "underground"; });
    var currMemberTierRank = tierRankMap(members, memberKeyOf, function (m) { return validTier(m.tier) || "underground"; });
    var prevMemberTierRank = snapshotTierRankMap(snapMembers, hints.members || {}, currMemberTier);
    members.forEach(function (m) {
      var k = memberKeyOf(m);
      if (!k) return;
      var prev = snapMembers[k];
      var tr = currMemberTierRank[k], ptr = prevMemberTierRank[k];
      var rec = { rankDelta: null, followersDelta: null, tierRankDelta: null, isNew: false };
      rec.tierRank = (tr === undefined) ? null : tr;
      rec.tierRankDelta = (tr !== undefined && ptr !== undefined) ? (ptr - tr) : null;
      if (!prev || !isIntegerNumber(prev.rank) || !isIntegerNumber(prev.followers)) {
        rec.isNew = true;
      } else {
        rec.rankDelta = prev.rank - Number(m.rank);
        rec.followersDelta = Number(m.followers) - prev.followers;
      }
      result.members[k] = rec;
    });

    /* #114941 — 그룹 합계 증감은 양쪽 스냅샷 모두에 있던 공통 멤버(both snapshots) 기준.
     *  졸업·이탈 멤버의 팔로워를 빼지 않는다. 이전 스냅샷 team 레코드에 members(핸들 목록)가 있을 때만
     *  공통 멤버로 다시 계산하고, 없으면(예전 스냅샷) followersSum 차이로 폴백한다.
     *  구성이 바뀐 팀은 memberCompositionChanged · membersAddedCount · membersRemovedCount ·
     *  membersComparedCount 를 남겨 UI 가 「구성 변경 제외 / メンバー変動除く」 로 구분한다. */
    var currFollowers = {};
    members.forEach(function (m) {
      var h = memberKeyOf(m), f = Number(m.followers);
      if (h && m.followers !== null && m.followers !== undefined && isFinite(f)) currFollowers[h] = f;
    });
    function teamMembersOf(t) {
      var tk = teamKeyOf(t), out = {}, hs;
      if (Array.isArray(t.memberHandles)) hs = t.memberHandles;
      else {
        hs = [];
        members.forEach(function (m) { if (String(m.teamKey || "") === tk) hs.push(memberKeyOf(m)); });
      }
      hs.forEach(function (h) {
        var k = String(h || "").trim().toLowerCase().replace(/^@/, "");
        if (k && currFollowers[k] !== undefined) out[k] = currFollowers[k];
      });
      return out;
    }
    var currTeamTier = {};
    teams.forEach(function (t) { var k = teamKeyOf(t); if (k) currTeamTier[k] = validTier(t.tier) || "underground"; });
    var currTeamTierRank = tierRankMap(teams, teamKeyOf, function (t) { return validTier(t.tier) || "underground"; });
    var prevTeamTierRank = snapshotTierRankMap(snapTeams, hints.teams || {}, currTeamTier);
    teams.forEach(function (t) {
      var k = teamKeyOf(t);
      if (!k) return;
      var prev = snapTeams[k];
      var tr = currTeamTierRank[k], ptr = prevTeamTierRank[k];
      var rec = { rankDelta: null, followersDelta: null, tierRankDelta: null, isNew: false,
        memberCompositionChanged: false, membersAddedCount: null, membersRemovedCount: null, membersComparedCount: null };
      rec.tierRank = (tr === undefined) ? null : tr;
      rec.tierRankDelta = (tr !== undefined && ptr !== undefined) ? (ptr - tr) : null;
      if (!prev || !isIntegerNumber(prev.rank) || !isIntegerNumber(prev.followersSum)) {
        rec.isNew = true;
      } else {
        rec.rankDelta = prev.rank - Number(t.rank);
        if (Array.isArray(prev.members)) {
          var cm = teamMembersOf(t);
          var pm = {};
          prev.members.forEach(function (h) {
            var kk = String(h || "").trim().toLowerCase().replace(/^@/, "");
            var r = snapMembers[kk];
            if (kk && r && isIntegerNumber(r.followers)) pm[kk] = Number(r.followers);
          });
          var common = [], added = 0, removed = 0;
          Object.keys(cm).forEach(function (kk) { if (pm[kk] !== undefined) common.push(kk); else added += 1; });
          Object.keys(pm).forEach(function (kk) { if (cm[kk] === undefined) removed += 1; });
          rec.membersAddedCount = added;
          rec.membersRemovedCount = removed;
          rec.membersComparedCount = common.length;
          rec.memberCompositionChanged = (added > 0 || removed > 0);
          if (common.length) {
            var cs = 0, ps = 0;
            common.forEach(function (kk) { cs += Number(cm[kk]); ps += Number(pm[kk]); });
            rec.followersDelta = cs - ps;
          }
        } else {
          rec.followersDelta = Number(t.followersSum) - prev.followersSum;
        }
      }
      result.teams[k] = rec;
    });
    return result;
  }

  /* 기간 오버레이 — 주(기본)는 문서에 들어 있는 기존 등락 값을 그대로 쓰고,
   * 다른 기간은 그 기간 스냅샷에서 다시 계산한 값으로 갈아 끼운다. 데이터가 없으면 등락 없음(null). */
  function cloneWithDeltas(item, d) {
    var out = {};
    for (var k in item) { if (Object.prototype.hasOwnProperty.call(item, k)) out[k] = item[k]; }
    out.rankDelta = d ? d.rankDelta : null;
    out.followersDelta = d ? d.followersDelta : null;
    out.tierRankDelta = d ? d.tierRankDelta : null;
    out.isNew = d ? !!d.isNew : false;
    // #114941 — 구성 변경(공통 멤버 기준 비교) 표시도 기간 오버레이에 따라 갈아 끼운다.
    out.memberCompositionChanged = d ? !!d.memberCompositionChanged : false;
    out.membersAddedCount = d ? d.membersAddedCount : null;
    out.membersRemovedCount = d ? d.membersRemovedCount : null;
    out.membersComparedCount = d ? d.membersComparedCount : null;
    return out;
  }
  function viewMember(m) {
    if (state.period === "week" || !m) return m;
    var d = (state.periodDeltas && state.periodDeltas.members) ? state.periodDeltas.members[memberKeyOf(m)] : null;
    return cloneWithDeltas(m, d);
  }
  function viewTeam(t) {
    if (state.period === "week" || !t) return t;
    var d = (state.periodDeltas && state.periodDeltas.teams) ? state.periodDeltas.teams[teamKeyOf(t)] : null;
    return cloneWithDeltas(t, d);
  }

  /* 상단 등락 안내 한 줄 — 기간별 문구. 상태 없음(축적 중)은 컴팩트 안내 + is-pending(중립색). */
  function deltaNoteState(doc) {
    var T = tr();
    if (!doc || doc.isSample) return { text: "", pending: false, hidden: true };
    if (state.period === "week") {
      if (doc.comparedTo) {
        // #114941 — 비교 간격이 6일 미만이면 「전주 대비」 대신 실제 비교 기간을 그대로 적는다.
        var span = periodSpanDays(doc);
        var from = shortMonthDay(doc.comparedTo), to = shortDateTime(asOfValue(doc));
        if (span !== null && span < HONEST_WEEK_MIN_DAYS && from && to) {
          return { text: T.deltaNoteRange(from, to), pending: false, hidden: false };
        }
        return { text: T.deltaNoteCompared(doc.comparedTo), pending: false, hidden: false };
      }
      return { text: T.deltaNotePending, pending: false, hidden: false };
    }
    if (state.periodError) return { text: T.periodLoadError, pending: true, hidden: false };
    if (state.periodActiveDate) return { text: T.deltaNotePeriod(T.periodWide[state.period], state.periodActiveDate), pending: false, hidden: false };
    var start = accumulationStart(doc) || String(doc.checkedAt || "");
    var ym = expectedAvailableMonth(doc, state.period);
    return { text: T.accumulating(start, ym), pending: true, hidden: false };
  }
  function compactDelta(n, lang) {
    var v = Math.abs(Number(n));
    if (!isFinite(v)) return "";
    if (v < 1000) return exactNumber(v);
    if (v < 10000) return (v / 1000).toFixed(1).replace(/\.0$/, "") + "K";
    return compactNumber(v, lang);
  }
  function rankDeltaBadge(item, compared, lang) {
    var cmp = (compared === undefined) ? comparedTo() : compared;
    if (!cmp || !item) return "";
    var T = STR[lang] || STR.ko;
    if (item.isNew === true) {
      return '<span class="rank-delta new" title="' + esc(T.deltaNewAria) + '" aria-label="' + esc(T.deltaNewAria) + '">NEW</span>';
    }
    var d = item.rankDelta;
    if (d === null || d === undefined || !isFinite(Number(d))) return "";
    d = Math.round(Number(d));
    if (d > 0) {
      var upLabel = T.deltaUpAria(d);
      return '<span class="rank-delta up" title="' + esc(upLabel) + '" aria-label="' + esc(upLabel) + '">' + esc("▲ " + exactNumber(d)) + "</span>";
    }
    if (d < 0) {
      var downLabel = T.deltaDownAria(Math.abs(d));
      return '<span class="rank-delta down" title="' + esc(downLabel) + '" aria-label="' + esc(downLabel) + '">' + esc("▼ " + exactNumber(Math.abs(d))) + "</span>";
    }
    return '<span class="rank-delta same" title="' + esc(T.deltaSameAria) + '" aria-label="' + esc(T.deltaSameAria) + '">—</span>';
  }
  function followersDeltaHtml(item, compared, lang) {
    var cmp = (compared === undefined) ? comparedTo() : compared;
    if (!cmp || !item || item.isNew === true) return "";
    var d = item.followersDelta;
    if (d === null || d === undefined || !isFinite(Number(d))) return "";
    var T = STR[lang] || STR.ko;
    d = Number(d);
    if (d > 0) {
      var upLabel = T.fdeltaUpAria(exactNumber(d));
      return '<span class="rank-fdelta up" title="' + esc(upLabel) + '" aria-label="' + esc(upLabel) + '">' + esc("(+" + compactDelta(d, lang) + ")") + "</span>";
    }
    if (d < 0) {
      var downLabel = T.fdeltaDownAria(exactNumber(Math.abs(d)));
      return '<span class="rank-fdelta down" title="' + esc(downLabel) + '" aria-label="' + esc(downLabel) + '">' + esc("(-" + compactDelta(d, lang) + ")") + "</span>";
    }
    return '<span class="rank-fdelta same" title="' + esc(T.fdeltaSameAria) + '" aria-label="' + esc(T.fdeltaSameAria) + '">(±0)</span>';
  }
  /* 「메이저/지하」 필터 탭에서는 전체 순위 기준 rankDelta 대신 같은 tier 안 순위 등락(tierRankDelta)을 그린다.
   * 2026-12-30 #114452 — 지하/메이저 1위에 '전체 기준 ▼1' 배지가 붙던 모순 수정. 전체 탭은 기존 rankDelta 그대로. */
  function tierScopedItem(item) {
    if (!item || (state.tier !== "major" && state.tier !== "underground")) return null;
    if (item.isNew === true) return { isNew: true, rankDelta: null };
    if (item.tierRankDelta === null || item.tierRankDelta === undefined) return null;
    return { isNew: false, rankDelta: item.tierRankDelta };
  }
  /* 지역 탭(오사카·도쿄·나고야·후쿠오카·기타)이 켜져 있고 검색·그룹 필터가 없을 때는
   * 「지금 보이는 목록 기준」 지역 내 순위 1,2,3… 을 크게 보여 준다(#116671).
   * 그룹 필터·검색어를 입력하면 기존 원칙대로 원래 순위를 유지한다. */
  function regionRankActive() {
    if (state.region === "all") return false;
    if (state.tab === "members") {
      if (String(state.search || "").trim()) return false;
      if (state.team && state.team !== "all") return false;
    }
    return true;
  }
  /* 지역 순위 옆에 작게 병기하는 원래 카테고리 순위 — 예: `地下 #138` · `全体 #281` */
  function originRankLabel(item) {
    var T = tr();
    if (!item) return "";
    if ((state.tier === "major" || state.tier === "underground") && item.tierRank !== null && item.tierRank !== undefined) {
      return T.originRank(state.tier === "major" ? T.tierMajor : T.tierUnderground, item.tierRank);
    }
    if (item.rank === null || item.rank === undefined) return "";
    return T.originRank(T.originAll, item.rank);
  }
  function rankPosHtml(rank, item, subLabel, regional) {
    if (regional) {
      // 지역 내 순위 모드 — 지역별 과거 스냅샷이 없으므로 등락 배지는 붙이지 않고 원래 순위를 작게 병기한다.
      return '<div class="rank-pos regional">' + rankNoHtml(rank, "regional") +
        (subLabel ? '<span class="rank-subrank" title="' + esc(subLabel) + '">' + esc(subLabel) + "</span>" : "") +
        "</div>";
    }
    var scoped = tierScopedItem(item);
    var badge = scoped ? rankDeltaBadge(scoped, comparedTo(), state.lang)
                       : rankDeltaBadge(item, comparedTo(), state.lang);
    if (!badge) return rankNoHtml(rank);
    return '<div class="rank-pos">' + rankNoHtml(rank) + badge + "</div>";
  }

  function memberRowHtml(m, displayRank, subLabel, regional) {
    var T = tr();
    var m = viewMember(m);
    var name = displayName(m);
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(m.team || "");
    var handleUrl = /^https?:/i.test(m.xUrl || "") ? m.xUrl : (m.handle ? "https://x.com/" + m.handle : "");
    var handleHtml = "";
    if (m.handle && handleUrl) {
      handleHtml = '<a class="rank-handle" href="' + esc(handleUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' +
        esc(T.handleAria(name)) + '">@' + esc(m.handle) + "</a>";
    }
    var rank = displayRank || m.rank;
    return '<li class="rank-row member-row" data-rank="' + esc(rank) + '" data-team-key="' + esc(m.teamKey || "") + '" data-tier="' + esc(tierOf(m)) + '" data-category="' + esc(m.category || "") + '" data-team-card="' + esc(m.team || "") + '" data-origin-rank="' + esc(m.rank) + '">' +
      rankPosHtml(Number(rank), m, subLabel, regional) +
      avatarHtml(m.photo, name, name) +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<button type="button" class="rank-name rank-name-btn" aria-label="' + esc(T.teamLinkAria(m.team || name)) + '">' + esc(name) + "</button>" +
          (m.team ? '<a class="rank-team" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(m.team)) + '">' + esc(m.team) + "</a>" : "") +
          tierBadgeHtml(m) +
        "</div>" +
        '<div class="rank-meta">' + handleHtml + "</div>" +
      "</div>" +
      figureHtml(m.followers, T.followersAria(exactNumber(m.followers)), m) +
      "</li>";
  }

  function teamRowHtml(t, displayRank, subLabel, regional) {
    var T = tr();
    var t = viewTeam(t);
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(t.name || "");
    var counted = Number(t.countedMembers) || 0;
    var total = Number(t.memberCount) || counted;
    var badge = t.partial ? '<span class="rank-badge partial">' + esc(T.partial(counted, total)) + "</span>"
      : '<span class="rank-badge full">' + esc(T.full(counted, total)) + "</span>";
    // #114941 — 멤버 구성이 바뀐 팀(추가·제외)은 증감이 공통 멤버 기준임을 작은 배지로 정직하게 알린다.
    var compBadge = "";
    if (t.memberCompositionChanged === true) {
      compBadge = '<span class="rank-badge comp" title="' +
        esc(T.compTitle(Number(t.membersAddedCount) || 0, Number(t.membersRemovedCount) || 0, Number(t.membersComparedCount) || 0)) +
        '">' + esc(T.compChanged) + "</span>";
    }
    var officialLink = "";
    if (t.officialX && /^https?:/i.test(t.officialX)) {
      officialLink = '<a class="rank-handle" href="' + esc(t.officialX) + '" target="_blank" rel="noopener noreferrer" aria-label="' +
        esc((t.name || "") + " " + T.officialX) + '">' + esc(T.officialX) + "</a>";
    }
    var officialFollowers;
    if (t.officialXFollowers !== null && t.officialXFollowers !== undefined && isFinite(Number(t.officialXFollowers))) {
      officialFollowers = '<span class="rank-meta-item">' + esc(T.officialFollowers(compactNumber(t.officialXFollowers, state.lang) + " (" + exactNumber(t.officialXFollowers) + ")")) + "</span>";
    } else {
      officialFollowers = '<span class="rank-meta-item">' + esc(T.noOfficialFollowers) + "</span>";
    }
    var rank = displayRank || t.rank;
    return '<li class="rank-row team-row" data-rank="' + esc(rank) + '" data-team-key="' + esc(t.teamKey || "") + '" data-tier="' + esc(tierOf(t)) + '" data-category="' + esc(t.category || "") + '" data-team-card="' + esc(t.name || "") + '" data-origin-rank="' + esc(t.rank) + '">' +
      rankPosHtml(Number(rank), t, subLabel, regional) +
      avatarHtml(t.photo, t.name, t.name, "team-ava") +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<a class="rank-name rank-name-link" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(t.name)) + '">' + esc(t.name) + "</a>" +
          badge + compBadge + tierBadgeHtml(t) +
        "</div>" +
        '<div class="rank-meta">' +
          '<span class="rank-meta-item">' + esc(T.counted(counted, total)) + "</span>" +
          officialLink + officialFollowers +
        "</div>" +
      "</div>" +
      figureHtml(t.followersSum, T.followersAria(exactNumber(t.followersSum)), t) +
      "</li>";
  }

  /* ---------- 🌐 SNS 합계 행 ----------
   * 합계 = X + YouTube + Instagram + TikTok(실측). 미수집 플랫폼은 합계에서 뺀다.
   * 값이 없는 플랫폼은 0 이 아니라 「미수집 / 未収集」으로, 합계에 들어간 SNS 조합은 배지로 보여 준다. */
  var SNS_PLAT_META = [
    { key: "x", label: "X", field: "x" },
    { key: "youtube", label: "YouTube", field: "youtube" },
    { key: "instagram", label: "Instagram", field: "instagram" },
    { key: "tiktok", label: "TikTok", field: "tiktok" }
  ];
  /* 플랫폼 값 1개 표시 — 그룹 랭킹(snsMetaHtml)·멤버 랭킹(memberSnsMetaHtml) 공통 규칙 (2026-12-31 #119238).
   *  - 켜진 플랫폼: `.sns-plat.on` — 진하게, 합계에 들어간다.
   *  - 꺼진 플랫폼(값 있음): `.sns-plat.off` 흐림 + 회색 톤 + 작은 `合計外 / 합계 제외` 태그 — 합계에 안 들어감을 한눈에.
   *  - 꺼진 플랫폼(미수집): `.sns-plat.off.uncollected` + `未収集` — 이미 합계 밖 표기라 태그는 생략.
   *  꺼진 플랫폼은 값과 태그가 다른 줄로 떨어지지 않게 `.sns-plat-unit` 으로 묶는다. 개별 이름 하드코딩 없음. */
  function snsPlatHtml(p, v, on, T, opts) {
    var cls = "sns-plat " + (on ? "on" : "off");
    var onAttr = ' data-on="' + (on ? "1" : "0") + '"';
    /* opts.short (2027-01-01) — 멤버 카드 2×2 그리드처럼 좁은 칸에서는 약칭(X·IG·TT)으로 그린다.
     *  title 의 플랫폼 이름은 전체 이름 그대로 둔다. opts 없으면 기존 출력과 1바이트도 다르지 않다. */
    var label = (opts && opts.short && SNS_PLAT_SHORT[p.key]) ? SNS_PLAT_SHORT[p.key] : p.label;
    var title = esc(p.label + " " + (v !== null ? exactNumber(v) : T.snsUncollected));
    var inner;
    if (v !== null) {
      inner = '<span class="' + cls + '" data-plat="' + p.key + '"' + onAttr + ' title="' + title + '"><b>' + esc(label) + "</b> " + esc(compactNumber(v, state.lang)) + "</span>";
    } else {
      inner = '<span class="' + cls + ' uncollected" data-plat="' + p.key + '"' + onAttr + ' title="' + title + '"><b>' + esc(label) + "</b> " + esc(T.snsUncollected) + "</span>";
    }
    if (on) return inner;
    var tag = (v !== null)
      ? '<span class="sns-off-tag" data-sns-off="' + p.key + '">' + esc(T.snsExcluded) + "</span>"
      : "";
    return '<span class="sns-plat-unit off" data-plat="' + p.key + '">' + inner + tag + "</span>";
  }
  function snsMetaHtml(t) {
    var T = tr();
    return SNS_PLAT_META.map(function (p) {
      var v = t ? snsPlatValue(t, p.field || p.key) : null;
      return snsPlatHtml(p, v, !!state.snsSel[p.key], T);
    }).join("");
  }
  function snsBadgeHtml(t) {
    var T = tr();
    var badge = snsSelectedBadge(t);
    if (!badge) return "";
    return '<span class="rank-badge sns-cov" data-sns-badge="' + esc(badge) + '" title="' + esc(T.snsBadgeTitle(badge)) + '">' + esc(badge) + "</span>";
  }
  function snsRowHtml(t, displayRank, subLabel, regional, originRank) {
    var T = tr();
    if (!t) return "";
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(t.name || "");
    var rank = (displayRank === 0 || displayRank) ? displayRank : t.rank;
    var total = snsSelectedTotal(t);
    if (total === null) total = 0;
    var badge = snsSelectedBadge(t);
    var orig = (originRank !== undefined && originRank !== null) ? originRank : t.rank;
    return '<li class="rank-row team-row sns-row" data-rank="' + esc(rank) + '" data-team-key="' + esc(t.teamKey || "") + '" data-tier="' + esc(tierOf(t)) + '" data-category="' + esc(t.category || "") + '" data-team-card="' + esc(t.name || "") + '" data-sns-badge="' + esc(badge) + '" data-origin-rank="' + esc(orig) + '" data-sns-sel="' + esc(snsSelectedKeys().join("+")) + '">' +
      rankPosHtml(Number(rank), t, subLabel, regional) +
      avatarHtml(t.photo, t.name, t.name, "team-ava") +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<a class="rank-name rank-name-link" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(t.name)) + '">' + esc(t.name) + "</a>" +
          snsBadgeHtml(t) + tierBadgeHtml(t) +
        "</div>" +
        '<div class="rank-meta sns-meta">' + snsMetaHtml(t) + "</div>" +
      "</div>" +
      '<div class="rank-figure" title="' + esc(exactNumber(total)) + '" aria-label="' + esc(T.snsTotalAria(exactNumber(total))) + '">' +
        '<span class="rank-count">' + esc(compactNumber(total, state.lang)) + "</span>" +
        '<span class="rank-exact">' + esc(exactNumber(total)) + "</span></div>" +
      "</li>";
  }

  function normKey(text) {
    try {
      return String(text || "").normalize("NFKC").toLowerCase()
        .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, "");
    } catch (e) {
      return String(text || "").toLowerCase().replace(/\s+/g, "");
    }
  }

  /* ?team= 파라미터·그룹 배지 링크가 teamKey·팀명 어느 쪽이어도 맞는 teamKey 를 찾는다. */
  function resolveTeamKey(value) {
    var raw = String(value || "").trim();
    if (!raw) return "all";
    var teams = (state.data && state.data.teams) || [];
    var i;
    for (i = 0; i < teams.length; i++) {
      if (teams[i].teamKey === raw) return teams[i].teamKey;
    }
    for (i = 0; i < teams.length; i++) {
      if (teams[i].name === raw) return teams[i].teamKey;
    }
    var nraw = normKey(raw);
    if (nraw) {
      for (i = 0; i < teams.length; i++) {
        if (normKey(teams[i].name) === nraw || normKey(teams[i].teamKey) === nraw) return teams[i].teamKey;
      }
    }
    return "all";
  }

  function rebuildTeamSelect() {
    var sel = byId("rk-team-filter");
    if (!sel) return;
    var T = tr();
    var doc = state.data;
    var teams = ((doc && doc.teams) || []).filter(function (t) { return tierAllows(t) && regionAllows(t); });
    var html = '<option value="all">' + esc(T.allTeams) + "</option>";
    teams.forEach(function (t) {
      html += '<option value="' + esc(t.teamKey || "") + '">' + esc(t.name || "") + "</option>";
    });
    sel.innerHTML = html;
    var wanted = resolveTeamKey(state.team);
    var exists = wanted === "all" || teams.some(function (t) { return t.teamKey === wanted; });
    sel.value = exists ? wanted : "all";
    state.team = sel.value;
  }

  /* #114941 — 필터(팀·지역·검색)로 목록이 걸러져도 순위 배지는 1,2,3… 으로 다시 매기지 않고
   * 그 멤버·팀의 원래 순위를 그대로 보여 준다. 전체 탭이면 전체 순위(rank), 메이저/지하 탭이면
   * 같은 tier 안 순위(tierRank)다. */
  function displayRankOf(item) {
    if (!item) return "";
    if ((state.tier === "major" || state.tier === "underground") && item.tierRank !== null && item.tierRank !== undefined) {
      return item.tierRank;
    }
    return item.rank;
  }

  function renderMembers() {
    var T = tr();
    var list = byId("rk-member-list");
    var empty = byId("rk-member-empty");
    var res = byId("rk-member-result");
    if (!list) return;
    if (!state.data) { list.innerHTML = ""; return; }
    // 2026-12-31 #118129 — 멤버 랭킹 SNS 멀티 토글: [X] 단독이면 기존 X 랭킹(증감 ▲/▼ · 기간 탭) 100% 그대로,
    //  Instagram/TikTok 을 하나 이상 켜면 선택 실측값 합산·재순위 SNS 보드.
    var xOnly = memberIsXOnly();
    if (list.setAttribute) list.setAttribute("data-member-mode", xOnly ? "x" : "sns");
    if (list.classList) list.classList.toggle("sns-rank-list", !xOnly);
    syncMemberSnsNote();
    if (!xOnly) {
      if (!state.memberSns) {
        list.innerHTML = "";
        if (empty) { empty.hidden = false; empty.textContent = T.snsEmptyMembers; }
        if (res) res.textContent = "";
        return;
      }
      var B = memberSnsBoard();
      list.innerHTML = B.ordered.map(function (m) {
        var origin = B.scopedRank.get(m);
        if (B.regional) return memberSnsRowHtml(m, B.regionRank.get(m), snsRankOriginLabel(m, B.scopedRank), true, origin);
        return memberSnsRowHtml(m, origin, null, false, origin);
      }).join("");
      if (empty) { empty.hidden = B.teams.length > 0; empty.textContent = T.snsEmptyMembers; }
      if (res) res.textContent = memberSnsResultText(B.teams.length);
      return;
    }
    var rows = filteredMembers();
    // 순위 배지(#1, #2…)는 정렬을 바꿔도 멤버의 원래 순위(전체 rank · tier 필터면 tierRank)를 유지한다.
    //  필터·검색으로 걸러진 집합 안에서 1,2,3… 으로 다시 매기지 않는다(#114941).
    //  단 지역 탭이 켜져 있고 검색·그룹 필터가 없으면 이 지역 안 순위 1,2,3… 을 크게 보여 준다(#116671).
    var ordered = (state.sort === "asc")
      ? rows.slice().sort(function (a, b) { return (Number(a.followers) - Number(b.followers)) || ((a.rank || 0) - (b.rank || 0)); })
      : rows;
    var regional = regionRankActive();
    var regionRank = regional ? rankMapByDesc(rows, function (m) { return Number(m.followers) || 0; }) : null;
    list.innerHTML = ordered.map(function (m) {
      return regional ? memberRowHtml(m, regionRank.get(m), originRankLabel(m), true)
                      : memberRowHtml(m, displayRankOf(m));
    }).join("");
    if (empty) { empty.hidden = rows.length > 0; empty.textContent = T.noMembers; }
    if (res) res.textContent = T.result(rows.length, (state.data.members || []).length);
  }

  /* 👥 그룹 랭킹(통합) 결과 요약 — X 단독이면 기존 그룹 합계, 그 밖에는 선택 SNS 합계. */
  function groupResultText() {
    var T = tr();
    if (groupIsXOnly()) {
      var total = (state.data && Array.isArray(state.data.teams)) ? state.data.teams.length : 0;
      return T.snsResultDyn(visibleTeams().length, total, "X");
    }
    return state.sns ? snsResultText(visibleSnsTeams().length) : "";
  }
  /* 통합 탭의 모드별 안내문 — X 단독은 기존 그룹 합계 안내, 그 밖은 선택 SNS 실측값 안내(#117523 2줄 문구). */
  function syncGroupNotes(mode) {
    var noteT = byId("rk-team-note");
    var noteS = byId("rk-sns-note");
    if (noteT) noteT.hidden = mode !== "x";
    if (noteS) noteS.hidden = mode !== "sns";
  }

  /* ---------- 👥 그룹 랭킹 (통합) — 2026-12-30 #117724·#117732 ----------
   *  - [X]만 단독 ON: 기존 `그룹 합계 랭킹` 그대로 — 증감 ▲/▼ · 구성 변경 제외 · 멤버 수 · 공식 X · partial/full.
   *  - YT/IG/TT 를 하나 이상 켜면: 선택한 SNS 실측값만 합산·재정렬 + 미수집 표기 + 꺼진 플랫폼 opacity 0.36. */
  function renderTeams() {
    var T = tr();
    var list = byId("rk-team-list");
    var empty = byId("rk-team-empty");
    var res = byId("rk-team-result");
    if (!list) return;
    if (!state.data) { list.innerHTML = ""; return; }
    var xOnly = groupIsXOnly();
    syncGroupNotes(xOnly ? "x" : "sns");
    if (list.setAttribute) list.setAttribute("data-group-mode", xOnly ? "x" : "sns");
    if (list.classList) list.classList.toggle("sns-rank-list", !xOnly);
    if (xOnly) {
      var teams = visibleTeams();
      // 그룹 순위 배지도 같은 규칙: 필터와 무관하게 그 팀의 원래 순위(전체 rank · tier 필터면 tierRank).
      //  지역 탭이 켜져 있으면 그 지역 안 순위 1,2,3… 을 크게, 원래 순위를 작게 병기한다(#116671).
      var ordered = (state.sort === "asc")
        ? teams.slice().sort(function (a, b) { return (Number(a.followersSum) - Number(b.followersSum)) || ((a.rank || 0) - (b.rank || 0)); })
        : teams;
      var regional = regionRankActive();
      var regionRank = regional ? rankMapByDesc(teams, function (t) { return Number(t.followersSum) || 0; }) : null;
      list.innerHTML = ordered.map(function (t) {
        return regional ? teamRowHtml(t, regionRank.get(t), originRankLabel(t), true)
                        : teamRowHtml(t, displayRankOf(t));
      }).join("");
      if (empty) { empty.hidden = teams.length > 0; empty.textContent = T.noTeams; }
      if (res) res.textContent = groupResultText();
      return;
    }
    // SNS 합계 보드 (YT/IG/TT 중 하나 이상 ON) — 선택한 실측값만으로 순위 1,2,3…을 실시간 재부여.
    if (!state.sns) {
      list.innerHTML = "";
      if (empty) { empty.hidden = false; empty.textContent = T.snsEmpty; }
      if (res) res.textContent = "";
      return;
    }
    var B = snsBoard();
    list.innerHTML = B.ordered.map(function (t) {
      var origin = B.scopedRank.get(t);
      if (B.regional) return snsRowHtml(t, B.regionRank.get(t), snsRankOriginLabel(t, B.scopedRank), true, origin);
      return snsRowHtml(t, origin, null, false, origin);
    }).join("");
    if (empty) { empty.hidden = B.teams.length > 0; empty.textContent = T.snsEmpty; }
    if (res) res.textContent = snsResultText(B.teams.length);
  }

  /* 🌐 SNS 합계 보드 — 선택 플랫폼 합계로 순위 1,2,3…을 실시간 재부여.
   *  - 전체 / 메이저 / 지하: tier 안에서 다시 매긴 순위(#114452 와 같은 결)
   *  - 지역 탭: 지역 안 순위를 크게 + 원래(전체/지하) 순위를 작게 병기(#116671 유지) */
  function snsBoard() {
    var all = snsAllSelectedTeams();
    var globalRank = rankMapByDesc(all, snsSelectedTotal);
    var tierFiltered = state.tier === "major" || state.tier === "underground";
    var scoped = tierFiltered ? all.filter(tierAllows) : all;
    var scopedRank = tierFiltered ? rankMapByDesc(scoped, snsSelectedTotal) : globalRank;
    var teams = scoped.filter(regionAllows);
    var ordered = teams.slice().sort(function (a, b) { return snsCompare(a, b, state.sort === "asc" ? 1 : -1); });
    var regional = regionRankActive();
    var regionRank = regional ? rankMapByDesc(teams, snsSelectedTotal) : null;
    return { all: all, teams: teams, ordered: ordered, globalRank: globalRank, scopedRank: scopedRank, regionRank: regionRank, regional: regional };
  }
  function snsRankOriginLabel(item, rankMap) {
    var T = tr();
    var r = rankMap ? rankMap.get(item) : undefined;
    if (r === undefined) return "";
    if (state.tier === "major" || state.tier === "underground") {
      return T.originRank(state.tier === "major" ? T.tierMajor : T.tierUnderground, r);
    }
    return T.originRank(T.originAll, r);
  }
  /* 구 `renderSns` 호출부 호환 — 2026-12-30 #117724·#117732 부터 통합 `👥 그룹 랭킹` 렌더 하나로 합쳤다. */
  function renderSns() { renderTeams(); }

  /* ---------- 🌐 SNS 합계 플랫폼 멀티 토글 칩 ---------- */
  function syncSnsPlatChips() {
    var T = tr();
    document.querySelectorAll("[data-rk-sns-plat]").forEach(function (btn) {
      var key = btn.getAttribute("data-rk-sns-plat");
      var on = !!state.snsSel[key];
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    var reset = byId("rk-sns-plat-reset");
    if (reset) {
      var all = snsIsAllSelected();
      reset.textContent = all ? T.snsResetXOnly : T.snsResetAll;
      reset.setAttribute("data-mode", all ? "xonly" : "all");
    }
    var hint = byId("rk-sns-plat-hint");
    if (hint && !hint.hidden) hint.textContent = T.snsMinOne;
  }
  function hideSnsGuardHint() {
    if (state.snsHintTimer) { window.clearTimeout(state.snsHintTimer); state.snsHintTimer = null; }
    var hint = byId("rk-sns-plat-hint");
    if (hint) hint.hidden = true;
  }
  function showSnsGuardHint() {
    var hint = byId("rk-sns-plat-hint");
    if (!hint) return;
    hint.textContent = tr().snsMinOne;
    hint.hidden = false;
    if (state.snsHintTimer) window.clearTimeout(state.snsHintTimer);
    state.snsHintTimer = window.setTimeout(function () { state.snsHintTimer = null; hint.hidden = true; }, 2600);
  }
  /* keys 예: ["x"] · ["tiktok"] · ["x","instagram"] — 빈 배열이면 기본(X)로 되돌린다. */
  function setSnsSelection(keys) {
    var next = { x: false, youtube: false, instagram: false, tiktok: false };
    (Array.isArray(keys) ? keys : []).forEach(function (k) {
      if (SNS_PLAT_KEYS.indexOf(k) >= 0) next[k] = true;
    });
    if (snsSelKeys(next).length === 0) next.x = true;   // 최소 1개 ON 가드
    state.snsSel = next;
    hideSnsGuardHint();
    syncSnsPlatChips();
  }
  /* 마지막 1개 켜진 칩은 끄지 않는다(눌러도 유지 + 가벼운 안내 1줄). */
  function toggleSnsPlat(key) {
    if (SNS_PLAT_KEYS.indexOf(key) < 0) return false;
    var on = !!state.snsSel[key];
    if (on && snsSelectedKeys().length === 1) {
      showSnsGuardHint();
      return false;
    }
    var next = { x: !!state.snsSel.x, youtube: !!state.snsSel.youtube, instagram: !!state.snsSel.instagram, tiktok: !!state.snsSel.tiktok };
    next[key] = !on;
    state.snsSel = next;
    hideSnsGuardHint();
    syncSnsPlatChips();
    if (state.tab === "teams") {
      if (!groupIsXOnly() && !state.sns) loadSns();
      syncPeriodChrome();
      renderTeams();
      updateDynamicCopy();
    }
    return true;
  }

  /* ---------- 👤 멤버 랭킹 SNS 멀티 토글 칩 ([X] · Instagram · TikTok) — 2026-12-31 #118129 ----------
   *  - [X] 단독(기본): 기존 멤버 랭킹 그대로 — 증감 ▲/▼ · 기간 탭(주/월/분기/반년/연도) · 지역 순위.
   *  - Instagram/TikTok 을 하나 이상 켜면: 선택한 SNS 실측값만 더해 순위 1,2,3… 재부여 + 미수집 표기 + 꺼진 플랫폼 opacity 0.36.
   *  - 데이터는 data/idol_member_sns.json 을 IG/TT 를 처음 켤 때만 읽는다(지연 로드 · X 단독이면 요청 0). */
  function msnsSelKeys(sel) {
    var map = sel || state.msnsSel;
    return MEMBER_SNS_PLAT_KEYS.filter(function (k) { return !!map[k]; });
  }
  function memberSnsSelectedKeys() { return msnsSelKeys(); }
  function memberIsXOnly() {
    var keys = memberSnsSelectedKeys();
    return keys.length === 1 && keys[0] === "x";
  }
  function memberIsAllSelected() { return memberSnsSelectedKeys().length === MEMBER_SNS_PLAT_KEYS.length; }
  function memberSnsSelectionLabel() {
    var keys = memberSnsSelectedKeys();
    if (keys.length === 1) return SNS_PLAT_LABEL[keys[0]];
    return keys.map(function (k) { return SNS_PLAT_SHORT[k]; }).join("+");
  }
  /* 멤버별 플랫폼 실측값 — X 는 followers(>0), IG/TT 는 idol_member_sns.json byHandle[handle][key](>0). 없으면 null(미수집). */
  function memberPlatValue(m, key) {
    if (!m) return null;
    if (key === "x") {
      if (m.followers === null || m.followers === undefined) return null;
      var xv = Number(m.followers);
      return (isFinite(xv) && xv > 0) ? xv : null;
    }
    if (MEMBER_SNS_PLAT_KEYS.indexOf(key) < 0) return null;
    var byHandle = (state.memberSns && state.memberSns.byHandle) ? state.memberSns.byHandle : null;
    var rec = byHandle ? byHandle[memberKeyOf(m)] : null;
    if (!rec) return null;
    var v = rec[key];
    if (v === null || v === undefined) return null;
    var n = Number(v);
    return (isFinite(n) && n > 0) ? n : null;
  }
  function memberSnsSelectedTotal(m) {
    var keys = memberSnsSelectedKeys(), sum = 0, n = 0;
    for (var i = 0; i < keys.length; i++) {
      var v = memberPlatValue(m, keys[i]);
      if (v !== null) { sum += v; n++; }
    }
    return n > 0 ? sum : null;
  }
  function memberSnsSelectedBadge(m) {
    var parts = [];
    MEMBER_SNS_PLAT_KEYS.forEach(function (k) {
      if (state.msnsSel[k] && memberPlatValue(m, k) !== null) parts.push(SNS_PLAT_SHORT[k]);
    });
    return parts.join("+");
  }
  /* 🏅 플랫폼별 미니 순위 (2027-01-01) — 카드 안 `X 50.5万 #4` · `IG 52.1万 #1` · `TT 30.6万 #3`.
   *  - 플랫폼 실측값(>0)이 있는 멤버만 모아 내림차순 순위(동률은 원래 rank 순) — 그 플랫폼 기준 보드의 순위와 같은 번호.
   *  - tier 필터(메이저/지하)가 켜져 있으면 그 안에서 다시 매긴다(보드 scopedRank 와 같은 결).
   *  - 미수집·미개설(null/0)은 순위 자체가 없다 — 0 으로 채우거나 가짜 순위를 만들지 않는다. */
  var memberPlatRankCache = { data: null, memberSns: null, tier: "", maps: null };
  function memberPlatRankMaps() {
    var tier = (state.tier === "major" || state.tier === "underground") ? state.tier : "all";
    var c = memberPlatRankCache;
    if (c.data === state.data && c.memberSns === state.memberSns && c.tier === tier && c.maps) return c.maps;
    var members = (state.data && Array.isArray(state.data.members)) ? state.data.members : [];
    var scoped = (tier === "all") ? members : members.filter(function (m) { return tierOf(m) === tier; });
    var maps = {};
    MEMBER_SNS_PLAT_KEYS.forEach(function (key) {
      var measured = scoped.filter(function (m) { return memberPlatValue(m, key) !== null; });
      maps[key] = rankMapByDesc(measured, function (m) { return memberPlatValue(m, key); });
    });
    c.data = state.data; c.memberSns = state.memberSns; c.tier = tier; c.maps = maps;
    return maps;
  }
  function memberPlatRank(m, key) {
    if (!m || MEMBER_SNS_PLAT_KEYS.indexOf(key) < 0) return null;
    if (memberPlatValue(m, key) === null) return null;
    var map = memberPlatRankMaps()[key];
    if (!map) return null;
    var r = map.get(m);
    return (r === undefined) ? null : r;
  }
  function memberPlatRankAria(key, rank) {
    var T = tr();
    var label = SNS_PLAT_LABEL[key] || key;
    if (state.tier === "major" || state.tier === "underground") {
      return T.platRankAriaTier(state.tier === "major" ? T.tierMajor : T.tierUnderground, label, rank);
    }
    return T.platRankAria(label, rank);
  }
  /* 멤버 카드 SNS 2×2 그리드 셀 — 좁은 폭(320~390px)에서도 넘치지 않게 약칭(X·IG·TT) 라벨 +
   * 실측값 옆에 그 플랫폼 미니 순위(`#4`). 미수집은 뱃지 없이 `미수집 / 未収集` 만(가짜 0 금지). */
  function memberSnsMetaHtml(m) {
    var T = tr();
    return SNS_PLAT_META.filter(function (p) { return MEMBER_SNS_PLAT_KEYS.indexOf(p.key) >= 0; }).map(function (p) {
      var key = p.field || p.key;
      var v = memberPlatValue(m, key);
      var on = !!state.msnsSel[p.key];
      var rank = memberPlatRank(m, key);
      var badge = "";
      if (rank !== null) {
        var aria = memberPlatRankAria(key, rank);
        badge = '<span class="sns-mini-rank" data-plat="' + key + '" data-rank="' + rank + '" title="' + esc(aria) + '" aria-label="' + esc(aria) + '">#' + esc(rank) + "</span>";
      }
      return '<span class="sns-plat-cell" data-plat="' + key + '" data-on="' + (on ? "1" : "0") + '">' + snsPlatHtml(p, v, on, T, { short: true }) + badge + "</span>";
    }).join("");
  }
  function memberSnsBadgeHtml(m) {
    var T = tr();
    var badge = memberSnsSelectedBadge(m);
    if (!badge) return "";
    return '<span class="rank-badge sns-cov" data-sns-badge="' + esc(badge) + '" title="' + esc(T.snsBadgeTitle(badge)) + '">' + esc(badge) + "</span>";
  }
  /* SNS 보드 행 — memberRowHtml 과 같은 뼈대. 증감(▲/▼·(+18))은 넣지 않는다(IG/TT 는 증감 스냅샷 없음). */
  function memberSnsRowHtml(m, displayRank, subLabel, regional, originRank) {
    var T = tr();
    if (!m) return "";
    var name = displayName(m);
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(m.team || "");
    var handleUrl = /^https?:/i.test(m.xUrl || "") ? m.xUrl : (m.handle ? "https://x.com/" + m.handle : "");
    var handleHtml = "";
    if (m.handle && handleUrl) {
      handleHtml = '<a class="rank-handle" href="' + esc(handleUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' +
        esc(T.handleAria(name)) + '">@' + esc(m.handle) + "</a>";
    }
    var rank = (displayRank === 0 || displayRank) ? displayRank : m.rank;
    var total = memberSnsSelectedTotal(m);
    if (total === null) total = 0;
    var badge = memberSnsSelectedBadge(m);
    var orig = (originRank !== undefined && originRank !== null) ? originRank : m.rank;
    var posItem = { rankDelta: null, tierRankDelta: null, isNew: false };
    return '<li class="rank-row member-row sns-row" data-rank="' + esc(rank) + '" data-team-key="' + esc(m.teamKey || "") + '" data-tier="' + esc(tierOf(m)) + '" data-category="' + esc(m.category || "") + '" data-team-card="' + esc(m.team || "") + '" data-sns-badge="' + esc(badge) + '" data-origin-rank="' + esc(orig) + '" data-sns-sel="' + esc(memberSnsSelectedKeys().join("+")) + '">' +
      rankPosHtml(Number(rank), posItem, subLabel, regional) +
      avatarHtml(m.photo, name, name) +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<button type="button" class="rank-name rank-name-btn" aria-label="' + esc(T.teamLinkAria(m.team || name)) + '">' + esc(name) + "</button>" +
          (m.team ? '<a class="rank-team" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(m.team)) + '">' + esc(m.team) + "</a>" : "") +
          memberSnsBadgeHtml(m) + tierBadgeHtml(m) +
        "</div>" +
        '<div class="rank-meta sns-meta sns-plat-grid" data-sns-grid="1">' + handleHtml + memberSnsMetaHtml(m) + "</div>" +
      "</div>" +
      '<div class="rank-figure" title="' + esc(exactNumber(total)) + '" aria-label="' + esc(T.snsTotalAria(exactNumber(total))) + '">' +
        '<span class="rank-count">' + esc(compactNumber(total, state.lang)) + "</span>" +
        '<span class="rank-exact">' + esc(exactNumber(total)) + "</span></div>" +
      "</li>";
  }
  function memberSnsCompare(a, b, dir) {
    var d = (Number(memberSnsSelectedTotal(a)) - Number(memberSnsSelectedTotal(b))) * dir;
    if (d) return d;
    return (a.rank || 0) - (b.rank || 0);
  }
  /* 검색어(이름·한글 이름·핸들·@핸들·팀)·그룹 필터 — 기존 filteredMembers() 와 같은 규칙. */
  function memberSnsMatchesFilters(m) {
    var team = state.team;
    if (team !== "all" && m.teamKey !== team) return false;
    var terms = String(state.search || "").toLowerCase().split(/\s+/).filter(Boolean);
    if (!terms.length) return true;
    var hay = [m.name, m.nameKo, m.handle, "@" + m.handle, m.team].join(" ").toLowerCase();
    for (var i = 0; i < terms.length; i++) {
      if (hay.indexOf(terms[i]) < 0) return false;
    }
    return true;
  }
  /* SNS 보드 — snsBoard() 의 멤버 버전. 선택 합계 내림차순으로 1,2,3… 재부여.
   *  - 전체 / 메이저 / 지하: tier 안에서 다시 매긴 순위
   *  - 지역 탭(검색·팀 필터 없음): 지역 안 순위를 크게 + 원래(전체/지하) 보드 순위를 작게 병기 */
  function memberSnsBoard() {
    var members = (state.data && Array.isArray(state.data.members)) ? state.data.members : [];
    var all = members.filter(function (m) { return memberSnsSelectedTotal(m) !== null; });
    var globalRank = rankMapByDesc(all, memberSnsSelectedTotal);
    var tierFiltered = state.tier === "major" || state.tier === "underground";
    var scoped = tierFiltered ? all.filter(tierAllows) : all;
    var scopedRank = tierFiltered ? rankMapByDesc(scoped, memberSnsSelectedTotal) : globalRank;
    var regionScoped = scoped.filter(regionAllows);
    var teams = regionScoped.filter(memberSnsMatchesFilters);
    var ordered = teams.slice().sort(function (a, b) { return memberSnsCompare(a, b, state.sort === "asc" ? 1 : -1); });
    var regional = regionRankActive();
    var regionRank = regional ? rankMapByDesc(teams, memberSnsSelectedTotal) : null;
    return { all: all, teams: teams, ordered: ordered, globalRank: globalRank, scopedRank: scopedRank, regionRank: regionRank, regional: regional };
  }
  function memberSnsResultText(shown) {
    var T = tr();
    if (!state.data || !state.memberSns) return "";
    var count = (shown === undefined || shown === null) ? memberSnsBoard().teams.length : shown;
    var total = (state.data.members || []).length;
    return T.snsResultDynMembers(count, total, memberSnsResultLabel());
  }
  /* 결과 문구 기준 라벨 — 3개 모두(종합)는 `종합(X+IG+TT)` 로 풀어 쓴다. */
  function memberSnsResultLabel() {
    var keys = memberSnsSelectedKeys();
    if (keys.length === MEMBER_SNS_PLAT_KEYS.length) return tr().memberViewTotal + "(X+IG+TT)";
    return memberSnsSelectionLabel();
  }
  /* 2027-01-01 — 멤버 랭킹 SNS 기준 전환 칩(종합 · X · Instagram · TikTok · 단일 선택).
   *  종합 = X+Instagram+TikTok 실측 합계 / X·Instagram·TikTok = 그 플랫폼 실측값이 있는 멤버만 그 기준으로 순위.
   *  내부 상태(msnsSel)는 기존 멀티 선택 엔진을 그대로 쓴다 — 전환 칩은 그 부분집합을 고르는 것뿐이다. */
  var MEMBER_VIEW_MODES = ["total", "x", "instagram", "tiktok"];
  function memberViewMode() {
    var keys = memberSnsSelectedKeys();
    if (keys.length === MEMBER_SNS_PLAT_KEYS.length) return "total";
    if (keys.length === 1) return keys[0];
    return "";   // 2개 조합(레거시 다중 선택 API)은 전환 칩 어디에도 속하지 않는다
  }
  function setMemberView(mode) {
    if (MEMBER_VIEW_MODES.indexOf(mode) < 0) return false;
    setMemberSnsSelection(mode === "total" ? MEMBER_SNS_PLAT_KEYS.slice() : [mode]);
    return true;
  }
  function syncMemberSnsNote() {
    var note = byId("rk-member-sns-note");
    if (!note) return;
    var xOnly = memberIsXOnly();
    note.hidden = xOnly;
    if (xOnly) return;
    var T = tr();
    var keys = memberSnsSelectedKeys();
    if (keys.length === MEMBER_SNS_PLAT_KEYS.length) note.textContent = T.memberNoteTotal;
    else if (keys.length === 1) note.textContent = T.memberNoteSingle(SNS_PLAT_LABEL[keys[0]]);
    else note.textContent = T.memberNoteCombined(memberSnsSelectionLabel());
  }
  function syncMemberSnsPlatChips() {
    var T = tr();
    var mode = memberViewMode();
    document.querySelectorAll("[data-rk-msns-mode]").forEach(function (btn) {
      var on = btn.getAttribute("data-rk-msns-mode") === mode;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    document.querySelectorAll("[data-rk-msns-plat]").forEach(function (btn) {
      var key = btn.getAttribute("data-rk-msns-plat");
      var on = !!state.msnsSel[key];
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
    var reset = byId("rk-msns-plat-reset");
    if (reset) {
      var all = memberIsAllSelected();
      reset.textContent = all ? T.snsResetXOnly : T.snsResetAllMembers;
      reset.setAttribute("data-mode", all ? "xonly" : "all");
    }
    var hint = byId("rk-msns-plat-hint");
    if (hint && !hint.hidden) hint.textContent = T.snsMinOne;
  }
  function hideMsnsGuardHint() {
    if (state.msnsHintTimer) { window.clearTimeout(state.msnsHintTimer); state.msnsHintTimer = null; }
    var hint = byId("rk-msns-plat-hint");
    if (hint) hint.hidden = true;
  }
  function showMsnsGuardHint() {
    var hint = byId("rk-msns-plat-hint");
    if (!hint) return;
    hint.textContent = tr().snsMinOne;
    hint.hidden = false;
    if (state.msnsHintTimer) window.clearTimeout(state.msnsHintTimer);
    state.msnsHintTimer = window.setTimeout(function () { state.msnsHintTimer = null; hint.hidden = true; }, 2600);
  }
  function applyMemberSnsChrome() {
    syncMemberSnsPlatChips();
    syncMemberSnsNote();
    if (state.data) {
      syncPeriodChrome();
      renderMembers();
      updateDynamicCopy();
    }
  }
  /* keys 예: ["x"] · ["x","instagram"] · ["x","instagram","tiktok"] — 빈 배열이면 기본(X)로 되돌린다. */
  function setMemberSnsSelection(keys) {
    var next = { x: false, instagram: false, tiktok: false };
    (Array.isArray(keys) ? keys : []).forEach(function (k) {
      if (MEMBER_SNS_PLAT_KEYS.indexOf(k) >= 0) next[k] = true;
    });
    if (msnsSelKeys(next).length === 0) next.x = true;   // 최소 1개 ON 가드
    state.msnsSel = next;
    hideMsnsGuardHint();
    syncMemberSnsPlatChips();
    if (!memberIsXOnly() && !state.memberSns) loadMemberSns();
    applyMemberSnsChrome();
  }
  /* 마지막 1개 켜진 칩은 끄지 않는다(눌러도 유지 + 가벼운 안내 1줄). */
  function toggleMemberSnsPlat(key) {
    if (MEMBER_SNS_PLAT_KEYS.indexOf(key) < 0) return false;
    var on = !!state.msnsSel[key];
    if (on && memberSnsSelectedKeys().length === 1) {
      showMsnsGuardHint();
      return false;
    }
    var next = { x: !!state.msnsSel.x, instagram: !!state.msnsSel.instagram, tiktok: !!state.msnsSel.tiktok };
    next[key] = !on;
    state.msnsSel = next;
    hideMsnsGuardHint();
    syncMemberSnsPlatChips();
    if (!memberIsXOnly() && !state.memberSns) loadMemberSns();
    applyMemberSnsChrome();
    return true;
  }
  /* doc.members → handle 소문자 맵(byHandle). 조인 키 = X 핸들(memberKeyOf). */
  function memberSnsByHandle(doc) {
    if (!doc || !Array.isArray(doc.members)) return null;
    var byHandle = {};
    doc.members.forEach(function (r) {
      if (r && r.handle) byHandle[String(r.handle).toLowerCase()] = r;
    });
    doc.byHandle = byHandle;
    return doc;
  }
  function loadMemberSns() {
    if (state.memberSns || state.memberSnsLoading) return;
    state.memberSnsLoading = true;
    fetch(MEMBER_SNS_DATA_URL, { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (doc) {
        state.memberSnsLoading = false;
        if (!doc || !Array.isArray(doc.members)) throw new Error("bad schema");
        state.memberSns = memberSnsByHandle(doc);
        state.memberSnsFailed = false;
        renderMembers();
        updateDynamicCopy();
      })
      .catch(function () {
        state.memberSnsLoading = false;
        state.memberSnsFailed = true;
        renderMembers();
        updateDynamicCopy();
      });
  }

  /* 필터된 집합 안에서 값 내림차순 등수(동률은 원래 순위 순) — 정렬과 별개로 배지에 쓰는 실제 순위. */
  function rankMapByDesc(list, valueOf) {
    var sorted = list.slice().sort(function (a, b) {
      var d = Number(valueOf(b)) - Number(valueOf(a));
      if (d) return d;
      return (a.rank || 0) - (b.rank || 0);
    });
    var map = new Map();
    sorted.forEach(function (item, i) { map.set(item, i + 1); });
    return map;
  }

  function renderStats() {
    var doc = state.data;
    if (!doc) return;
    var counts = doc.counts || {};
    var totalTeams = (doc.teams || []).length;
    var partial = counts.partialTeams;
    if (partial === undefined || partial === null) {
      partial = (doc.teams || []).filter(function (t) { return t.partial; }).length;
    }
    var mc = byId("rk-member-count");
    if (mc) mc.textContent = exactNumber(counts.members !== undefined ? counts.members : (doc.members || []).length);
    var tc = byId("rk-team-count");
    if (tc) tc.textContent = exactNumber(counts.teams !== undefined ? counts.teams : totalTeams);
    var pc = byId("rk-partial-count");
    if (pc) pc.textContent = exactNumber(partial);
    // 집계 시점 카드: 연도(작은 줄) 2026 / 월·일(큰 숫자) 12/28
    var checked = byId("rk-checked-at");
    var yearEl = byId("rk-checked-year");
    var checkedRaw = String(doc.checkedAt || "").trim();
    var dm = /^(\d{4})-(\d{2})-(\d{2})$/.exec(checkedRaw);
    if (dm) {
      if (checked) checked.textContent = dm[2] + "/" + dm[3];
      if (yearEl) yearEl.textContent = dm[1];
    } else {
      if (checked) checked.textContent = checkedRaw || "—";
      if (yearEl) yearEl.textContent = "—";
    }
  }

  function renderAll() {
    renderStats();
    rebuildTeamSelect();
    applyPeriod(false);
  }

  /* ---------- 증감 기간 탭: 주 / 월 / 분기 / 반년 / 연도 ---------- */
  function refreshLists() {
    renderMembers();
    renderTeams();
    updateDynamicCopy();
  }
  function syncPeriodChips() {
    document.querySelectorAll("[data-rk-period]").forEach(function (btn) {
      var on = btn.getAttribute("data-rk-period") === state.period;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }
  /* 선택한 기간의 스냅샷을 찾아(있으면) 동적으로 읽고 등락을 다시 계산한다. 없으면 등락 없음 + 축적 중 안내. */
  function applyPeriod(forceLoad) {
    var doc = state.data;
    if (!doc) return;
    if (state.period === "week") {
      state.periodDeltas = null;
      state.periodError = false;
      state.periodActiveDate = doc.comparedTo ? String(doc.comparedTo) : "";
      refreshLists();
      return;
    }
    var date = pickSnapshotDate(doc, state.period);
    state.periodError = false;
    state.periodActiveDate = date || "";
    state.periodDeltas = null;
    if (!date) { refreshLists(); return; }
    var cached = state.snapCache[date];
    if (cached && cached.status === "ready") {
      state.periodDeltas = computePeriodDeltas(doc, cached.data, date);
      refreshLists();
      return;
    }
    if (cached && cached.status === "error") {
      state.periodActiveDate = "";
      state.periodError = true;
      refreshLists();
      return;
    }
    // 로드 중에는 등락 없이 안내만 (숫자를 지어내지 않는다)
    refreshLists();
    if (cached && cached.status === "loading" && !forceLoad) return;
    state.snapCache[date] = { status: "loading", data: null };
    var reqPeriod = state.period;
    var reqId = ++state.periodReqId;
    fetch(SNAPSHOTS_BASE + date + ".json", { cache: "force-cache" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (snap) {
        if (!snap || typeof snap !== "object" || !snap.members || !snap.teams) throw new Error("bad snapshot");
        state.snapCache[date] = { status: "ready", data: snap };
        if (state.period !== reqPeriod || state.periodActiveDate !== date || reqId !== state.periodReqId) return;
        if (!state.data) return;
        state.periodDeltas = computePeriodDeltas(state.data, snap, date);
        refreshLists();
      })
      .catch(function () {
        state.snapCache[date] = { status: "error", data: null };
        if (state.period !== reqPeriod || state.periodActiveDate !== date || reqId !== state.periodReqId) return;
        state.periodActiveDate = "";
        state.periodError = true;
        refreshLists();
      });
  }
  function setPeriod(key, silent) {
    if (PERIOD_KEYS.indexOf(key) < 0) key = "week";
    state.period = key;
    syncPeriodChips();
    applyPeriod(true);
    if (!silent && window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
      window.OshisteGA4.event("filter_use", { filter_type: "ranking_period", filter_value: key });
    }
  }

  /* ---------- 탭 (👤 멤버 랭킹 / 👥 그룹 랭킹 2탭 · 2026-12-30 #117724·#117732) ---------- */
  /* X 증감 기간 탭은 선택한 칩이 X 단독일 때만 유효하다 — 그룹 랭킹은 YT/IG/TT, 멤버 랭킹은 IG/TT 를 켜면 기간 정보가 없어 숨긴다. */
  function periodControlsVisible() { return state.tab === "members" ? memberIsXOnly() : groupIsXOnly(); }
  function syncPeriodChrome() {
    var periodChips = byId("rk-period-chips");
    if (periodChips) periodChips.hidden = !periodControlsVisible();
    if (!periodControlsVisible()) {
      var deltaNote = byId("rk-delta-note");
      if (deltaNote) deltaNote.hidden = true;
    }
  }
  function switchTab(tab, silent) {
    state.tab = normalizeTab(tab) || "members";
    var buttons = document.querySelectorAll("[data-rk-tab]");
    buttons.forEach(function (btn) {
      var on = btn.getAttribute("data-rk-tab") === state.tab;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
      btn.setAttribute("tabindex", on ? "0" : "-1");
    });
    var pm = byId("rk-panel-members");
    var pt = byId("rk-panel-teams");
    if (pm) pm.hidden = state.tab !== "members";
    if (pt) pt.hidden = state.tab !== "teams";
    syncPeriodChrome();
    if (state.tab === "teams") {
      if (!groupIsXOnly() && !state.sns) loadSns();
      syncSnsPlatChips();
      renderTeams();
    }
    if (state.tab === "members") {
      if (!memberIsXOnly() && !state.memberSns) loadMemberSns();
      syncMemberSnsPlatChips();
      renderMembers();
    }
    if (!silent && window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
      window.OshisteGA4.event("filter_use", { filter_type: "ranking_tab", filter_value: state.tab });
    }
    if (!silent) updateDynamicCopy();
  }

  /* ---------- 데이터 로드 ---------- */
  function loadSns() {
    if (state.sns || state.snsLoading) return;
    state.snsLoading = true;
    fetch(SNS_DATA_URL, { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (doc) {
        state.snsLoading = false;
        if (!doc || !Array.isArray(doc.teams)) throw new Error("bad schema");
        state.sns = doc;
        state.snsFailed = false;
        renderTeams();
        updateDynamicCopy();
      })
      .catch(function () {
        state.snsLoading = false;
        state.snsFailed = true;
        renderTeams();
        updateDynamicCopy();
      });
  }
  function load() {
    var loading = byId("loading");
    var errorBox = byId("load-error");
    state.failed = false;
    show(loading);
    hide(errorBox);
    fetch(DATA_URL, { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (doc) {
        if (!doc || !Array.isArray(doc.members) || !Array.isArray(doc.teams)) throw new Error("bad schema");
        state.data = doc;
        state.loaded = true;
        hide(loading);
        renderAll();
        loadSns();  // SNS 합계 데이터는 따로 읽는다 — 실패해도 X 랭킹은 그대로 보인다.
      })
      .catch(function () {
        state.failed = true;
        hide(loading);
        show(errorBox);
      });
  }

  function syncLang() {
    state.lang = currentLang();
    applyStaticCopy();
    if (state.data) {
      rebuildTeamSelect();
      renderMembers();
      renderTeams();
      updateDynamicCopy();
    }
  }

  function init() {
    state.lang = currentLang();

    var initialTier = queryParam("tier");
    if (initialTier === "major" || initialTier === "underground") state.tier = initialTier;
    var initialRegion = queryParam("region");
    if (REGION_KEYS.indexOf(initialRegion) >= 0) state.region = initialRegion;
    var rawTab = queryParam("tab");
    var rawHash = window.location.hash || "";
    var initialTab = normalizeTab(rawTab);
    if (!initialTab) initialTab = normalizeTab(rawHash);
    // 🌐 SNS 토글 직행 파라미터 — `?tab=sns`·`#sns` 는 4개 SNS 전부 ON, `?sns=...` 는 지정한 플랫폼만 ON.
    var snsRaw = queryParam("sns");
    if (snsRaw !== "") {
      var snsParamKeys = parseSnsParam(snsRaw);
      setSnsSelection(snsParamKeys || ["x"]);   // 잘못된 값은 기본 X 단독 폴백
      if (!initialTab && snsParamKeys) initialTab = "teams";
    } else if (isSnsTabAlias(rawTab) || isSnsTabAlias(rawHash)) {
      setSnsSelection(SNS_PLAT_KEYS.slice());
      if (!initialTab) initialTab = "teams";
    }
    if (initialTab) state.tab = initialTab;
    var initialTeam = queryParam("team");
    if (initialTeam) state.team = initialTeam;
    var initialPeriod = queryParam("period");
    if (PERIOD_KEYS.indexOf(initialPeriod) >= 0) state.period = initialPeriod;

    // 증감 기간 탭 (주 / 월 / 분기 / 반년 / 연도) — 기본 선택 주.
    document.querySelectorAll("[data-rk-period]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setPeriod(btn.getAttribute("data-rk-period"));
      });
    });
    syncPeriodChips();

    var tabs = document.querySelectorAll("[data-rk-tab]");
    tabs.forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.getAttribute("data-rk-tab"));
      });
    });
    switchTab(state.tab, true);

    // 전체 / 메이저 / 지하 필터 칩 — 멤버 탭·그룹 합계 탭에 똑같이 걸린다.
    function syncTierChips() {
      document.querySelectorAll("[data-rk-tier]").forEach(function (btn) {
        var on = btn.getAttribute("data-rk-tier") === state.tier;
        btn.classList.toggle("active", on);
        btn.setAttribute("aria-pressed", on ? "true" : "false");
      });
    }
    function setTier(tier, silent) {
      state.tier = (tier === "major" || tier === "underground") ? tier : "all";
      syncTierChips();
      if (state.data) {
        rebuildTeamSelect();
        renderMembers();
        renderTeams();
        updateDynamicCopy();
      }
      if (!silent && window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
        window.OshisteGA4.event("filter_use", { filter_type: "ranking_tier", filter_value: state.tier });
      }
    }
    document.querySelectorAll("[data-rk-tier]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setTier(btn.getAttribute("data-rk-tier"));
      });
    });
    syncTierChips();

    // 지역(활동 거점) 필터 칩 — 전체 / 오사카 / 도쿄 / 기타. tier 필터와 AND 로 함께 걸린다.
    function syncRegionChips() {
      document.querySelectorAll("[data-rk-region]").forEach(function (btn) {
        var on = btn.getAttribute("data-rk-region") === state.region;
        btn.classList.toggle("active", on);
        btn.setAttribute("aria-pressed", on ? "true" : "false");
      });
    }
    function setRegion(region, silent) {
      state.region = (region === "all" || REGION_KEYS.indexOf(region) >= 0) ? region : "all";
      syncRegionChips();
      if (state.data) {
        rebuildTeamSelect();
        renderMembers();
        renderTeams();
        updateDynamicCopy();
      }
      if (!silent && window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
        window.OshisteGA4.event("filter_use", { filter_type: "ranking_region", filter_value: state.region });
      }
    }
    document.querySelectorAll("[data-rk-region]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        setRegion(btn.getAttribute("data-rk-region"));
      });
    });
    syncRegionChips();

    // 🌐 SNS 합계 플랫폼 멀티 토글 칩 — 기본 X만 ON, 누를 때마다 합계·순위 실시간 재계산.
    document.querySelectorAll("[data-rk-sns-plat]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-rk-sns-plat");
        if (!toggleSnsPlat(key)) return;
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_sns_platform", filter_value: snsSelectedKeys().join("+") });
        }
      });
    });
    var snsReset = byId("rk-sns-plat-reset");
    if (snsReset) {
      snsReset.addEventListener("click", function () {
        setSnsSelection(snsIsAllSelected() ? ["x"] : ["x", "youtube", "instagram", "tiktok"]);
        if (state.tab === "teams") { renderTeams(); updateDynamicCopy(); syncPeriodChrome(); }
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_sns_platform_reset", filter_value: snsSelectedKeys().join("+") });
        }
      });
    }
    syncSnsPlatChips();

    // 👤 멤버 랭킹 SNS 기준 전환 칩 (2027-01-01) — 종합 · X · Instagram · TikTok 단일 선택.
    document.querySelectorAll("[data-rk-msns-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var mode = btn.getAttribute("data-rk-msns-mode");
        if (!setMemberView(mode)) return;
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_member_sns_platform", filter_value: memberSnsSelectedKeys().join("+") });
        }
      });
    });
    // 레거시 멀티 토글 훅(HTML 에는 없음 · API 호환용)
    document.querySelectorAll("[data-rk-msns-plat]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = btn.getAttribute("data-rk-msns-plat");
        if (!toggleMemberSnsPlat(key)) return;
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_member_sns_platform", filter_value: memberSnsSelectedKeys().join("+") });
        }
      });
    });
    var msnsReset = byId("rk-msns-plat-reset");
    if (msnsReset) {
      msnsReset.addEventListener("click", function () {
        setMemberSnsSelection(memberIsAllSelected() ? ["x"] : MEMBER_SNS_PLAT_KEYS);
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_member_sns_platform_reset", filter_value: memberSnsSelectedKeys().join("+") });
        }
      });
    }
    syncMemberSnsPlatChips();

    var search = byId("rk-search");
    if (search) {
      search.addEventListener("input", function () {
        state.search = String(search.value || "").trim();
        renderMembers();
        updateDynamicCopy();
        if (state.searchTimer) window.clearTimeout(state.searchTimer);
        state.searchTimer = window.setTimeout(function () {
          state.searchTimer = null;
          var v = String(search.value || "").replace(/\s+/g, " ").trim();
          if (!v) return;
          if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
            window.OshisteGA4.event("search_use", { search_term: v.slice(0, 50), search_length: v.length });
          }
        }, 600);
      });
    }

    var sel = byId("rk-team-filter");
    if (sel) {
      sel.addEventListener("change", function () {
        state.team = sel.value || "all";
        renderMembers();
        updateDynamicCopy();
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_team", filter_value: state.team });
        }
      });
    }

    // 정렬 — 많은 순(기본) / 적은 순. 멤버는 팔로워, 그룹은 합계 기준(두 탭 공통).
    var sortSel = byId("rk-sort");
    if (sortSel) {
      sortSel.value = state.sort;
      sortSel.addEventListener("change", function () {
        state.sort = sortSel.value === "asc" ? "asc" : "desc";
        renderMembers();
        renderTeams();
        updateDynamicCopy();
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_sort", filter_value: state.tab + ":" + state.sort });
        }
      });
    }

    var retry = byId("retry-btn");
    if (retry) retry.addEventListener("click", load);

    // 랭킹 행(그룹명·사진·멤버)과 급변 배너 행([data-team-card] 버튼)을 누르면 해당 팀의 팀 카드 팝업을 바로 연다.
    // 팀 카드 스크립트가 없으면 기존 링크(idol-stay.html?team=…)대로 이동한다 — 명시적 data-x-fallback 이 있는
    // 급변 배너 행만 @handle X 프로필로 폴백한다(#114768·#114770).
    // 𝕏 @handle · 공식 X 링크(rank-handle)는 기존처럼 X 로 이동한다.
    document.addEventListener("click", function (e) {
      var t = e.target;
      if (!t || !t.closest) return;
      if (t.closest("a.rank-handle")) return;
      var node = t.closest("[data-team-card]");
      if (!node) return;
      var teamName = node.getAttribute("data-team-card");
      if (!teamName) return;
      if (window.OshisteTeamCard && typeof window.OshisteTeamCard.open === "function") {
        e.preventDefault();
        window.OshisteTeamCard.open(teamName, node, {});
        return;
      }
      var xFallback = node.getAttribute("data-x-fallback");
      if (xFallback) {
        e.preventDefault();
        try { window.open(xFallback, "_blank", "noopener,noreferrer"); } catch (err) { window.location.href = xFallback; }
      }
    });

    var lt = byId("lang-toggle");
    if (lt) {
      // landing.js 가 먼저 언어를 바꾼 뒤(같은 클릭) 그 값을 읽어 동적 목록을 다시 그린다.
      lt.addEventListener("click", function () {
        window.setTimeout(syncLang, 0);
      });
    }

    syncLang();
    load();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  // 테스트·디버그용 (브라우저 밖에서는 쓰지 않는다)
  if (typeof window !== "undefined") {
    window.RankingCore = {
      STR: STR,
      compactNumber: compactNumber,
      exactNumber: exactNumber,
      isStale: isStale,
      tierOf: tierOf,
      tierAllows: tierAllows,
      regionOf: regionOf,
      regionAllows: regionAllows,
      rankMapByDesc: rankMapByDesc,
      switchTab: switchTab,
      resolveTeamKey: resolveTeamKey,
      memberRow: memberRowHtml,
      teamRow: teamRowHtml,
      snsRow: snsRowHtml,
      snsMeta: snsMetaHtml,
      snsPlatHtml: snsPlatHtml,
      snsBadge: snsBadgeHtml,
      snsBoard: snsBoard,
      snsSelectedTotal: snsSelectedTotal,
      snsSelectedKeys: snsSelectedKeys,
      snsSelectionLabel: snsSelectionLabel,
      snsSelectedBadge: snsSelectedBadge,
      snsResultText: snsResultText,
      snsIsAllSelected: snsIsAllSelected,
      snsPlatValue: snsPlatValue,
      snsRankOriginLabel: snsRankOriginLabel,
      toggleSnsPlat: toggleSnsPlat,
      setSnsSelection: setSnsSelection,
      setSort: function (s) { state.sort = s === "asc" ? "asc" : "desc"; },
      SNS_PLAT_KEYS: SNS_PLAT_KEYS,
      visibleSnsTeams: visibleSnsTeams,
      /* 👤 멤버 랭킹 SNS 멀티 토글 칩 (#118129) — 테스트·디버그용 */
      MEMBER_SNS_PLAT_KEYS: MEMBER_SNS_PLAT_KEYS,
      memberSnsRow: memberSnsRowHtml,
      memberSnsMeta: memberSnsMetaHtml,
      memberSnsBadge: memberSnsBadgeHtml,
      memberSnsBoard: memberSnsBoard,
      memberSnsSelectedTotal: memberSnsSelectedTotal,
      memberSnsSelectedBadge: memberSnsSelectedBadge,
      memberSnsSelectedKeys: memberSnsSelectedKeys,
      memberSnsSelectionLabel: memberSnsSelectionLabel,
      memberSnsResultLabel: memberSnsResultLabel,
      memberSnsResultText: memberSnsResultText,
      MEMBER_VIEW_MODES: MEMBER_VIEW_MODES,
      memberViewMode: memberViewMode,
      setMemberView: setMemberView,
      memberPlatRank: memberPlatRank,
      memberPlatRankMaps: memberPlatRankMaps,
      memberSnsIsAllSelected: memberIsAllSelected,
      memberPlatValue: memberPlatValue,
      memberIsXOnly: memberIsXOnly,
      toggleMemberSnsPlat: toggleMemberSnsPlat,
      setMemberSnsSelection: setMemberSnsSelection,
      setMemberSnsData: function (doc) { state.memberSns = doc ? memberSnsByHandle(doc) : null; },
      getMemberSns: function () { return state.memberSns; },
      regionRankActive: regionRankActive,
      originRankLabel: originRankLabel,
      noteWrapHtml: noteWrapHtml,
      setSnsData: function (doc) { state.sns = doc || null; },
      setTab: function (tab) { state.tab = normalizeTab(tab) || "members"; },
      getTab: function () { return state.tab; },
      normalizeTab: normalizeTab,
      parseSnsParam: parseSnsParam,
      isSnsTabAlias: isSnsTabAlias,
      groupIsXOnly: groupIsXOnly,
      groupResultText: groupResultText,
      periodControlsVisible: periodControlsVisible,
      setRegion: function (region) { state.region = (region === "all" || REGION_KEYS.indexOf(region) >= 0) ? region : "all"; },
      setSearch: function (q) { state.search = String(q || ""); },
      setTeam: function (t) { state.team = t || "all"; },
      renderMembers: renderMembers,
      renderTeams: renderTeams,
      renderSns: renderSns,
      tierBadge: tierBadgeHtml,
      tierScopedItem: tierScopedItem,
      rankPosHtml: rankPosHtml,
      setTier: function (tier) { state.tier = (tier === "major" || tier === "underground") ? tier : "all"; },
      quarantineNews: quarantineNews,
      isNewsWorthy: isNewsWorthy,
      newsValidUntil: newsValidUntil,
      newsItemHtml: newsItemHtml,
      newsTeamName: newsTeamName,
      newsTeamHref: newsTeamHref,
      isQuarantinedNews: isQuarantinedNews,
      newsCandidates: newsCandidates,
      memberNewsCandidates: memberNewsCandidates,
      newsDeltaText: newsDeltaText,
      comparisonRange: comparisonRange,
      periodSpanDays: periodSpanDays,
      displayRankOf: displayRankOf,
      HONEST_WEEK_MIN_DAYS: HONEST_WEEK_MIN_DAYS,
      NEWS_MAX: NEWS_MAX,
      NEWS_MIN: { prev: NEWS_MIN_PREV, delta: NEWS_MIN_DELTA, pct: NEWS_MIN_PCT },
      /* 📅 기간 탭 (주/월/분기/반년/연도) — 순수 계산·테스트용 */
      periods: PERIODS,
      periodKeys: PERIOD_KEYS,
      periodLabel: periodLabel,
      addDaysYmd: addDaysYmd,
      availableSnapshotDates: availableSnapshotDates,
      accumulationStart: accumulationStart,
      pickSnapshotDate: pickSnapshotDate,
      expectedAvailableMonth: expectedAvailableMonth,
      computePeriodDeltas: computePeriodDeltas,
      deltaNoteState: deltaNoteState,
      viewMember: viewMember,
      viewTeam: viewTeam,
      comparedTo: comparedTo,
      memberKeyOf: memberKeyOf,
      teamKeyOf: teamKeyOf,
      setPeriodView: function (period, overlay, activeDate) {
        state.period = PERIOD_KEYS.indexOf(period) >= 0 ? period : "week";
        state.periodDeltas = overlay || null;
        state.periodActiveDate = activeDate || "";
        state.periodError = false;
      },
      setLang: function (lang) { state.lang = lang === "ja" ? "ja" : "ko"; },
      setData: function (doc) { state.data = doc || null; },
      delta: { rank: rankDeltaBadge, followers: followersDeltaHtml, compact: compactDelta }
    };
  }
})();
