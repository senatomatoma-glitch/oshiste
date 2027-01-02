/* 오시스테 — 주요 회장 원정 가이드 (venues.html)
 * data/venue_guides.json(35곳)을 읽어 지역 필터·KO/JA 전환을 처리한다.
 * - 모든 표시 문자열은 레코드의 *Ko / *Ja 필드를 골라 쓰고, KO 칸엔 일본어, JA 칸엔 한글이
 *   섞이지 않는다.
 * - 지도 링크는 공식 주소(addressJa) + 회장명(nameJa)으로 만든 Google Maps 검색 링크.
 * - 서버로 보내는 값은 없다.
 */
(function () {
  "use strict";

  var DATA_URL = "data/venue_guides.json";
  var LANG_PREF = "pref:lang";
  var LANG_ALT = "oshiste_lang";
  var MAP_SEARCH = "https://www.google.com/maps/search/?api=1&query=";
  // Airbnb 검색 호스트 — 사이트 공통 규칙(KO=airbnb.co.kr · JA=airbnb.jp)
  var AIRBNB_HOSTS = { ko: "https://www.airbnb.co.kr", ja: "https://www.airbnb.jp" };

  var STR = {
    ko: {
      docTitle: "오사카·도쿄 아이돌 라이브하우스·회장 원정 가이드 35곳 | 오시스테",
      metaDesc: "교세라돔 오사카·도쿄돔·K아레나 요코하마·일본 무도관·GMO 아레나 사이타마·우메다 amHALL·신사이바시 VARON·우메다 BANGBOO·시모키타자와 샹그리라·신주쿠 MARZ·Spotify O-WEST 등 주요 35개 회장의 가까운 역·출구·도보 시간, 코인락커·짐 보관, 입장·퇴장 팁을 공식 안내로 확인한 원정 가이드.",
      ariaLang: "언어 전환",
      regionKansai: "오사카·간사이",
      regionShutoken: "도쿄·수도권",
      regionOther: "나고야·후쿠오카",
      accessTitle: "🚉 가까운 역·출구·도보",
      stationNone: "공식 페이지에 역·출구·도보 시간 기재가 없어요. 아래 공식 액세스 페이지에서 확인해 주세요.",
      lockerTitle: "🎒 코인락커·짐 보관",
      lockerYes: "락커 있음",
      lockerNo: "락커 없음",
      lockerUnknown: "공식 안내 없음",
      tipsTitle: "🎟️ 입장·퇴장 팁",
      tipEntry: "입장",
      tipExit: "퇴장",
      stayTitle: "💤 난바·아메무라 숙소 연계",
      stayTitleNear: "💤 주변 추천 숙소",
      airbnb: "🏠 주변 Airbnb 숙소 찾기 ↗",
      airbnbAria: "이 회장 주변 Airbnb 숙소를 새 탭에서 검색",
      linkAccess: "공식 액세스 페이지 ↗",
      linkOfficial: "공식 사이트 ↗",
      linkMap: "📍 구글맵",
      verified: "공식 확인",
      sources: function (n) { return "출처 " + n + "건"; },
      empty: "이 지역에 해당하는 회장이 없어요.",
      error: "회장 가이드를 불러오지 못했어. 인터넷 연결을 확인하고 다시 시도해 줘."
    },
    ja: {
      docTitle: "大阪・東京アイドル ライブハウス・会場遠征ガイド35会場 | 推しステ",
      metaDesc: "京セラドーム大阪・東京ドーム・Kアリーナ横浜・日本武道館・GMOアリーナさいたま・梅田amHALL・心斎橋VARON・梅田BANGBOO・下北沢シャングリラ・新宿MARZ・Spotify O-WESTなど主要35会場の最寄駅・出口・徒歩時間、コインロッカー・荷物預かり、入退場のヒントを公式案内で確認した遠征ガイド。",
      ariaLang: "言語切替",
      regionKansai: "大阪・関西",
      regionShutoken: "東京・首都圏",
      regionOther: "名古屋・福岡",
      accessTitle: "🚉 最寄駅・出口・徒歩",
      stationNone: "公式ページに駅・出口・徒歩時間の記載がありません。下の公式アクセスページでご確認ください。",
      lockerTitle: "🎒 コインロッカー・荷物預かり",
      lockerYes: "ロッカーあり",
      lockerNo: "ロッカーなし",
      lockerUnknown: "公式案内なし",
      tipsTitle: "🎟️ 入退場のヒント",
      tipEntry: "入場",
      tipExit: "退場",
      stayTitle: "💤 難波・アメ村の宿泊連携",
      stayTitleNear: "💤 周辺のおすすめ宿",
      airbnb: "🏠 周辺のAirbnb宿を探す ↗",
      airbnbAria: "この会場周辺のAirbnb宿を新しいタブで検索",
      linkAccess: "公式アクセスページ ↗",
      linkOfficial: "公式サイト ↗",
      linkMap: "📍 Googleマップ",
      verified: "公式確認",
      sources: function (n) { return "出典 " + n + "件"; },
      empty: "この地域に該当する会場がありません。",
      error: "会場ガイドを読み込めなかったよ。通信状況を確認して、もう一度試してね。"
    }
  };

  var state = { lang: "ko", region: "all", venues: [], loaded: false };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function pick(obj, base, lang) {
    if (!obj) return "";
    var key = base + (lang === "ja" ? "Ja" : "Ko");
    var v = obj[key];
    if (v === null || v === undefined) {
      // JA 필드가 비어 있으면 KO 필드가 아니라 빈 값으로 둔다(언어 섞임 방지).
      return "";
    }
    return String(v);
  }
  function cur() { return STR[state.lang] || STR.ko; }
  function readLang() {
    // 우선순위: ① ?lang= ② 저장된 선택 ③ 브라우저 언어 ④ ko — assets/lang-detect.js
    if (typeof window !== "undefined" && window.OshisteLang && window.OshisteLang.detect) {
      return window.OshisteLang.detect();
    }
    try {
      var v = localStorage.getItem(LANG_PREF) || localStorage.getItem(LANG_ALT) || "ko";
      return v === "ja" ? "ja" : "ko";
    } catch (e) { return "ko"; }
  }
  function writeLang(lang) {
    try {
      localStorage.setItem(LANG_PREF, lang);
      localStorage.setItem(LANG_ALT, lang);
    } catch (e) {}
  }
  function bucket(group) {
    // 오사카·간사이(오사카 19 + 고베 1) / 도쿄·수도권(도쿄 9 + 요코하마 2 + 사이타마 1 + 지바 1) / 나고야·후쿠오카
    if (group === "osaka" || group === "kansai") return "kansai";
    if (group === "tokyo" || group === "yokohama" || group === "saitama" || group === "chiba") return "shutoken";
    return "other";
  }
  function mapUrl(v) {
    var q = ((v.addressJa || v.addressKo || "") + " " + (v.nameJa || v.nameKo || "")).trim();
    if (!q) return "";
    return MAP_SEARCH + encodeURIComponent(q);
  }

  /* 주변 Airbnb 숙소 검색 — data/idol_availability.json 의 공식 nearbySearchUrl 과 같은 지역 쿼리(v.airbnbQuery)만 쓴다. */
  function airbnbUrl(v, lang) {
    var aq = String((v && v.airbnbQuery) || "").trim();
    if (!aq) return "";
    var host = AIRBNB_HOSTS[lang] || AIRBNB_HOSTS.ko;
    return host + "/s/" + encodeURIComponent(aq) + "/homes";
  }

  function applyLang() {
    var lang = state.lang;
    var tr = cur();
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);
    document.title = tr.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", tr.metaDesc);
    var lt = document.getElementById("lang-toggle");
    if (lt) {
      lt.textContent = lang === "ja" ? "KO" : "JA";
      lt.setAttribute("aria-label", tr.ariaLang);
    }
    document.querySelectorAll("[data-ko][data-ja]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
  }

  function stationRow(s, lang, tr) {
    var line = pick(s, "line", lang);
    var station = pick(s, "station", lang);
    var exit = pick(s, "exit", lang);
    var walk = pick(s, "walk", lang);
    if (!walk && s.walkMinutes) walk = (lang === "ja" ? "徒歩約" + s.walkMinutes + "分" : "도보 약 " + s.walkMinutes + "분");
    var parts = [];
    if (line) parts.push('<span class="station-line">' + esc(line) + "</span>");
    if (station) parts.push('<span class="station-name">' + esc(station) + "</span>");
    if (exit) parts.push('<span class="station-exit">' + esc(exit) + "</span>");
    if (walk) parts.push('<span class="station-walk">' + esc(walk) + "</span>");
    if (!parts.length) return "";
    return '<li class="station-row">' + parts.join("") + "</li>";
  }

  function renderCard(v, lang, tr) {
    var name = pick(v, "name", lang) || (lang === "ja" ? v.nameJa : v.nameKo) || "";
    var alias = pick(v, "alias", lang);
    var area = pick(v, "area", lang);
    var address = pick(v, "address", lang);
    var summary = pick(v, "accessSummary", lang);
    var b = bucket(v.group);
    var regionLbl = b === "kansai" ? tr.regionKansai : (b === "shutoken" ? tr.regionShutoken : tr.regionOther);
    var regionCls = b === "kansai" ? "pill-osaka" : (b === "shutoken" ? "pill-tokyo" : "pill-other");

    var stations = Array.isArray(v.stations) ? v.stations : [];
    var stationHtml = stations.map(function (s) { return stationRow(s, lang, tr); }).join("");
    var stationNote = pick(v, "stationNote", lang);
    if (!stationHtml) {
      stationHtml = '<p class="venue-text">' + esc(stationNote || tr.stationNone) + "</p>";
    } else {
      stationHtml = '<ul class="station-list">' + stationHtml + "</ul>" +
        (stationNote ? '<p class="venue-text" style="margin-top:5px">' + esc(stationNote) + "</p>" : "");
    }

    var lk = v.lockers || {};
    var lkCls = lk.available === true ? " has-locker" : (lk.available === false ? " no-locker" : "");
    var lkBadge = lk.available === true ? tr.lockerYes : (lk.available === false ? tr.lockerNo : tr.lockerUnknown);
    var lkItems = (Array.isArray(lk.items) ? lk.items : []).map(function (it) {
      var txt = lang === "ja" ? it.ja : it.ko;
      return txt ? "<li>" + esc(txt) + "</li>" : "";
    }).join("");
    var lockerHtml = '<div class="locker-box' + lkCls + '">' +
      '<p class="locker-summary"><span class="pill pill-area">' + esc(lkBadge) + "</span> " + esc(pick(lk, "summary", lang)) + "</p>" +
      (lkItems ? '<ul class="locker-items">' + lkItems + "</ul>" : "") + "</div>";

    var tips = v.tips || {};
    var entry = (lang === "ja" ? tips.entryJa : tips.entryKo) || [];
    var exit = (lang === "ja" ? tips.exitJa : tips.exitKo) || [];
    function tipList(arr, cls) {
      return '<ul class="bullet-list ' + cls + '">' + arr.map(function (t) {
        return "<li>" + esc(t) + "</li>";
      }).join("") + "</ul>";
    }
    var tipsHtml = '<div class="tips-grid">' +
      (entry.length ? '<div class="tip-box"><h4>' + esc(tr.tipEntry) + "</h4>" + tipList(entry, "") + "</div>" : "") +
      (exit.length ? '<div class="tip-box"><h4>' + esc(tr.tipExit) + "</h4>" + tipList(exit, "mint") + "</div>" : "") +
      "</div>";

    var stay = pick(v, "stayLink", lang);
    var stayLbl = b === "kansai" ? tr.stayTitle : tr.stayTitleNear;
    // 주변 Airbnb 숙소 검색 — 공식 nearbySearchUrl 과 같은 지역 쿼리(v.airbnbQuery)만 쓴다.
    var airbnbHref = airbnbUrl(v, lang);
    var airbnbHtml = airbnbHref
      ? '<a class="stay-airbnb" href="' + esc(airbnbHref) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(tr.airbnbAria) + '">' + esc(tr.airbnb) + "</a>"
      : "";
    var stayHtml = (stay || airbnbHtml)
      ? '<div class="stay-box"><span class="stay-lbl">' + esc(stayLbl) + "</span>" + (stay ? '<span class="stay-text">' + esc(stay) + "</span>" : "") + airbnbHtml + "</div>"
      : "";

    var official = /^https?:\/\//i.test(v.officialUrl || "") ? v.officialUrl : "";
    var access = /^https?:\/\//i.test(v.accessUrl || "") ? v.accessUrl : "";
    var map = mapUrl(v);
    var links = [];
    if (access) links.push('<a class="venue-link" href="' + esc(access) + '" target="_blank" rel="noopener noreferrer">' + esc(tr.linkAccess) + "</a>");
    if (official && official !== access) links.push('<a class="venue-link" href="' + esc(official) + '" target="_blank" rel="noopener noreferrer">' + esc(tr.linkOfficial) + "</a>");
    if (map) links.push('<a class="venue-link map" href="' + esc(map) + '" target="_blank" rel="noopener noreferrer">' + esc(tr.linkMap) + "</a>");

    var srcCount = Array.isArray(v.sources) ? v.sources.length : 0;
    var verified = String(v.verifiedAt || "").slice(0, 10);
    var footBits = [];
    if (verified) footBits.push(tr.verified + " " + verified);
    if (srcCount) footBits.push(tr.sources(srcCount));

    return '<article class="venue-card' + (state.targetId === v.id ? " target" : "") + '" id="' + esc(v.id) +
      '" data-group="' + esc(v.group || "") + '" data-bucket="' + esc(b) + '">' +
      '<div class="venue-head">' +
        '<div class="venue-title-row">' +
          '<h2 class="venue-name">' + esc(name) + "</h2>" +
          '<span class="pill ' + regionCls + '">' + esc(regionLbl) + "</span>" +
        "</div>" +
        (alias ? '<p class="venue-alias">' + esc(alias) + "</p>" : "") +
        '<p class="venue-address">' + esc(address) + "</p>" +
      "</div>" +
      '<div class="venue-body">' +
        '<section class="venue-sec"><h3 class="sec-lbl">' + esc(tr.accessTitle) + "</h3>" +
          (summary ? '<p class="venue-text" style="margin-bottom:6px">' + esc(summary) + "</p>" : "") +
          stationHtml + "</section>" +
        '<section class="venue-sec"><h3 class="sec-lbl mint">' + esc(tr.lockerTitle) + "</h3>" + lockerHtml + "</section>" +
        '<section class="venue-sec"><h3 class="sec-lbl amber">' + esc(tr.tipsTitle) + "</h3>" + tipsHtml + "</section>" +
        stayHtml +
        '<div class="venue-links">' + links.join("") + "</div>" +
        '<div class="venue-foot"><span>' + esc(footBits.join(" · ")) + "</span><span>" + esc(area) + "</span></div>" +
      "</div>" +
      "</article>";
  }

  function renderList() {
    var box = document.getElementById("venue-list");
    if (!box) return;
    var lang = state.lang;
    var tr = cur();
    var list = state.venues.filter(function (v) {
      return state.region === "all" || bucket(v.group) === state.region;
    });
    if (!list.length) {
      box.innerHTML = '<p class="loading">' + esc(tr.empty) + "</p>";
      return;
    }
    box.innerHTML = list.map(function (v) { return renderCard(v, lang, tr); }).join("");
  }

  function focusHash() {
    var id = "";
    try { id = decodeURIComponent(String(location.hash || "").replace(/^#/, "")); } catch (e) { id = ""; }
    if (!id) return;
    var exists = state.venues.some(function (v) { return v.id === id; });
    if (!exists) return;
    if (state.region !== "all") {
      state.region = "all";
      syncFilterButtons();
    }
    state.targetId = id;
    renderList();
    var node = document.getElementById(id);
    if (node) {
      try { node.scrollIntoView({ behavior: "smooth", block: "start" }); }
      catch (e) { node.scrollIntoView(); }
    }
  }

  function syncFilterButtons() {
    document.querySelectorAll("[data-region-filter]").forEach(function (btn) {
      var on = btn.getAttribute("data-region-filter") === state.region;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-pressed", on ? "true" : "false");
    });
  }

  function load() {
    var loading = document.getElementById("loading");
    var errorBox = document.getElementById("load-error");
    if (loading) loading.hidden = false;
    if (errorBox) errorBox.hidden = true;
    fetch(DATA_URL, { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (doc) {
        state.venues = (doc && Array.isArray(doc.venues)) ? doc.venues : [];
        state.loaded = true;
        if (loading) loading.hidden = true;
        renderList();
        focusHash();
      })
      .catch(function () {
        if (loading) loading.hidden = true;
        if (errorBox) errorBox.hidden = false;
      });
  }

  function bind() {
    var lt = document.getElementById("lang-toggle");
    if (lt) {
      lt.addEventListener("click", function () {
        state.lang = state.lang === "ja" ? "ko" : "ja";
        writeLang(state.lang);
        applyLang();
        if (state.loaded) renderList();
      });
    }
    document.querySelectorAll("[data-region-filter]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.region = btn.getAttribute("data-region-filter") || "all";
        state.targetId = "";
        syncFilterButtons();
        if (state.loaded) renderList();
      });
    });
    var retry = document.getElementById("retry-btn");
    if (retry) retry.addEventListener("click", load);
    window.addEventListener("hashchange", focusHash);
  }

  function init() {
    state.lang = readLang();
    applyLang();
    bind();
    load();
  }

  if (typeof window !== "undefined") {
    window.VenuesCore = { STR: STR, esc: esc, pick: pick, bucket: bucket, mapUrl: mapUrl, airbnbUrl: airbnbUrl };
  }
  if (typeof document === "undefined" || !document.getElementById) return;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
