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
      newsUp: "🔺 급증",
      newsDown: "🔻 급감",
      newsMore: function (n) { return "외 " + n + "명"; },
      newsUntil: function (d) { return "~" + d + "까지"; },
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
      teamLinkAria: function (team) { return team + " の公演・宿を見る"; },
      handleAria: function (name) { return name + " のXプロフィール"; },
      deltaNotePending: "📈 次回更新から前週比を表示",
      deltaNoteCompared: function (d) { return "📈 前週比の変動（" + d + " 基準）"; },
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
      newsWhyUp: "急増のため一時保留・確認中",
      newsWhyDown: "急減のため一時保留・確認中",
      newsUp: "🔺 急増",
      newsDown: "🔻 急減",
      newsMore: function (n) { return "ほか" + n + "名"; },
      newsUntil: function (d) { return "~" + d + "まで"; },
      suffix: "万"
    }
  };

  /* tier: 전체 / 메이저 / 지하 필터 — 두 탭(멤버·그룹 합계)에 똑같이 걸리고,
   *       걸러진 목록 기준으로 순위(1, 2, 3…)를 다시 매긴다. data 의 tier 필드(major|underground)를 쓴다. */
  var state = { lang: "ko", tab: "members", tier: "all", region: "all", sort: "desc", data: null, search: "", team: "all", loaded: false, failed: false, searchTimer: null };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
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
      var totalM = (doc.members || []).length;
      resM.textContent = T.result(filteredMembers().length, totalM);
    }
    var resT = byId("rk-team-result");
    if (resT) resT.textContent = T.resultTeams(visibleTeams().length);
    // 📈 전주 대비 등락 안내 한 줄 — 비교 기준(comparedTo)이 아직 없으면 다음 갱신부터 표시한다고만 알린다.
    var deltaNote = byId("rk-delta-note");
    if (deltaNote) {
      if (doc.isSample) {
        deltaNote.hidden = true;
      } else if (doc.comparedTo) {
        deltaNote.hidden = false;
        deltaNote.textContent = T.deltaNoteCompared(doc.comparedTo);
      } else {
        deltaNote.hidden = false;
        deltaNote.textContent = T.deltaNotePending;
      }
    }
    renderNewsBanner();
  }

  /* ---------- 📰 최상단 급변 뉴스 배너 (data.quarantine → 자동 표시·자동 숨김) ----------
   * 2026-12-30 세나님 지시 #114296·#114310·#114322·#114380 — 급변 가드로 보류된 계정을
   * "다음 업데이트까지" 뉴스 배너로 보여 준다. 노이즈 규칙(3관문 AND):
   *   ① 직전 팔로워 prev >= 100   ② |증감| >= 100명   ③ |증감률| >= 20%
   *   → 1→2(+100%) 같은 소수 계정, 500,000→500,100(+0.02%) 같은 대형 계정의 평범한 변동은 뺀다.
   * 정렬: |deltaPct| 큰 순 → 동률이면 |delta| 큰 순. 표시는 최대 10명, 나머지는 '외 N명'/'ほかN名'.
   * 급변 계정이 0건(또는 규칙에 걸리는 계정이 없음)이거나 표시 기간(집계 시점 + 7일)이 지나면 숨긴다. */
  var NEWS_MAX = 10;
  var NEWS_MIN_PREV = 100;
  var NEWS_MIN_DELTA = 100;
  var NEWS_MIN_PCT = 0.20;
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
  function quarantineNews(doc) {
    var raw = (doc && Array.isArray(doc.quarantine)) ? doc.quarantine.slice() : [];
    var items = raw.filter(isNewsWorthy);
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
  function newsItemHtml(q, T) {
    var who = (q.team ? q.team + " " : "") + (q.name || "") + (q.handle ? " (" + "@" + q.handle + ")" : "");
    var nums = exactNumber(Number(q.previous)) + " → " + exactNumber(Number(q.current)) + " (" + newsPctText(newsPct(q)) + ")";
    var up = newsDelta(q) >= 0;
    var dir = up ? "up" : "down";
    return '<li class="rk-news-item ' + dir + '" data-dir="' + dir + '">' +
      '<span class="rk-news-dir ' + dir + '">' + esc(up ? T.newsUp : T.newsDown) + "</span>" +
      '<span class="rk-news-name">' + esc(who) + "</span>" +
      '<span class="rk-news-num">' + esc(nums) + "</span>" +
      '<span class="rk-news-why">' + esc(up ? T.newsWhyUp : T.newsWhyDown) + "</span>" +
      "</li>";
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
    if (!doc || doc.isSample || !news.shown.length || expired) {
      box.hidden = true;
      if (list) list.innerHTML = "";
      if (more) { more.hidden = true; more.textContent = ""; }
      if (untilEl) untilEl.textContent = "";
      return;
    }
    if (list) list.innerHTML = news.shown.map(function (q) { return newsItemHtml(q, T); }).join("");
    if (more) {
      more.hidden = news.hidden <= 0;
      more.textContent = news.hidden > 0 ? T.newsMore(news.hidden) : "";
    }
    if (untilEl) untilEl.textContent = until !== null ? T.newsUntil(jstDateText(until)) : "";
    box.hidden = false;
  }

  function visibleTeams() {
    return (state.data && state.data.teams ? state.data.teams : []).filter(function (t) {
      if (t.followersSum === null || t.followersSum === undefined || !isFinite(Number(t.followersSum))) return false;
      return tierAllows(t) && regionAllows(t);
    });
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

  function rankNoHtml(rank) {
    var cls = "rank-no";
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
    return (state.data && state.data.comparedTo) ? String(state.data.comparedTo) : "";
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
  function rankPosHtml(rank, item) {
    var scoped = tierScopedItem(item);
    var badge = scoped ? rankDeltaBadge(scoped, comparedTo(), state.lang)
                       : rankDeltaBadge(item, comparedTo(), state.lang);
    if (!badge) return rankNoHtml(rank);
    return '<div class="rank-pos">' + rankNoHtml(rank) + badge + "</div>";
  }

  function memberRowHtml(m, displayRank) {
    var T = tr();
    var name = displayName(m);
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(m.team || "");
    var handleUrl = /^https?:/i.test(m.xUrl || "") ? m.xUrl : (m.handle ? "https://x.com/" + m.handle : "");
    var handleHtml = "";
    if (m.handle && handleUrl) {
      handleHtml = '<a class="rank-handle" href="' + esc(handleUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' +
        esc(T.handleAria(name)) + '">@' + esc(m.handle) + "</a>";
    }
    var rank = displayRank || m.rank;
    return '<li class="rank-row member-row" data-rank="' + esc(rank) + '" data-team-key="' + esc(m.teamKey || "") + '" data-tier="' + esc(tierOf(m)) + '" data-category="' + esc(m.category || "") + '" data-team-card="' + esc(m.team || "") + '">' +
      rankPosHtml(Number(rank), m) +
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

  function teamRowHtml(t, displayRank) {
    var T = tr();
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(t.name || "");
    var counted = Number(t.countedMembers) || 0;
    var total = Number(t.memberCount) || counted;
    var badge = t.partial ? '<span class="rank-badge partial">' + esc(T.partial(counted, total)) + "</span>"
      : '<span class="rank-badge full">' + esc(T.full(counted, total)) + "</span>";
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
    return '<li class="rank-row team-row" data-rank="' + esc(rank) + '" data-team-key="' + esc(t.teamKey || "") + '" data-tier="' + esc(tierOf(t)) + '" data-category="' + esc(t.category || "") + '" data-team-card="' + esc(t.name || "") + '">' +
      rankPosHtml(Number(rank), t) +
      avatarHtml(t.photo, t.name, t.name, "team-ava") +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<a class="rank-name rank-name-link" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(t.name)) + '">' + esc(t.name) + "</a>" +
          badge + tierBadgeHtml(t) +
        "</div>" +
        '<div class="rank-meta">' +
          '<span class="rank-meta-item">' + esc(T.counted(counted, total)) + "</span>" +
          officialLink + officialFollowers +
        "</div>" +
      "</div>" +
      figureHtml(t.followersSum, T.followersAria(exactNumber(t.followersSum)), t) +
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

  function renderMembers() {
    var T = tr();
    var list = byId("rk-member-list");
    var empty = byId("rk-member-empty");
    var res = byId("rk-member-result");
    if (!list) return;
    if (!state.data) { list.innerHTML = ""; return; }
    var rows = filteredMembers();
    // 순위 배지(#1, #2…)는 정렬을 바꿔도 '팔로워 많은 순'(필터된 집합 내) 기준 실제 등수를 유지한다 — 오름차순으로 봐도 진짜 1위와 꼴찌가 보인다.
    var rankOf = rankMapByDesc(rows, function (m) { return m.followers; });
    var ordered = (state.sort === "asc")
      ? rows.slice().sort(function (a, b) { return (Number(a.followers) - Number(b.followers)) || ((a.rank || 0) - (b.rank || 0)); })
      : rows;
    list.innerHTML = ordered.map(function (m) { return memberRowHtml(m, rankOf.get(m)); }).join("");
    if (empty) empty.hidden = rows.length > 0;
    if (res) res.textContent = T.result(rows.length, (state.data.members || []).length);
  }

  function renderTeams() {
    var T = tr();
    var list = byId("rk-team-list");
    var empty = byId("rk-team-empty");
    var res = byId("rk-team-result");
    if (!list) return;
    if (!state.data) { list.innerHTML = ""; return; }
    var teams = visibleTeams();
    // 그룹 순위 배지도 같은 규칙: '합계 많은 순'(필터된 집합 내) 실제 등수를 유지한다.
    var rankOf = rankMapByDesc(teams, function (t) { return t.followersSum; });
    var ordered = (state.sort === "asc")
      ? teams.slice().sort(function (a, b) { return (Number(a.followersSum) - Number(b.followersSum)) || ((a.rank || 0) - (b.rank || 0)); })
      : teams;
    list.innerHTML = ordered.map(function (t) { return teamRowHtml(t, rankOf.get(t)); }).join("");
    if (empty) empty.hidden = teams.length > 0;
    if (res) res.textContent = T.resultTeams(teams.length);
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
    renderMembers();
    renderTeams();
    updateDynamicCopy();
  }

  /* ---------- 탭 ---------- */
  function switchTab(tab, silent) {
    state.tab = tab === "teams" ? "teams" : "members";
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
    if (!silent && window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
      window.OshisteGA4.event("filter_use", { filter_type: "ranking_tab", filter_value: state.tab });
    }
    if (!silent) updateDynamicCopy();
  }

  /* ---------- 데이터 로드 ---------- */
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
    var initialTab = queryParam("tab");
    if (initialTab !== "teams" && initialTab !== "members") {
      initialTab = (window.location.hash || "").replace(/^#/, "");
    }
    if (initialTab === "teams") state.tab = "teams";
    var initialTeam = queryParam("team");
    if (initialTeam) state.team = initialTeam;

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

    // 랭킹 행(그룹명·사진·멤버)을 누르면 해당 팀의 팀 카드 팝업을 바로 연다.
    // 팀 카드 스크립트가 없으면 기존 링크(idol-stay.html?team=…)대로 이동한다.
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
      tierBadge: tierBadgeHtml,
      tierScopedItem: tierScopedItem,
      rankPosHtml: rankPosHtml,
      setTier: function (tier) { state.tier = (tier === "major" || tier === "underground") ? tier : "all"; },
      quarantineNews: quarantineNews,
      isNewsWorthy: isNewsWorthy,
      newsValidUntil: newsValidUntil,
      newsItemHtml: newsItemHtml,
      NEWS_MAX: NEWS_MAX,
      delta: { rank: rankDeltaBadge, followers: followersDeltaHtml, compact: compactDelta }
    };
  }
})();
