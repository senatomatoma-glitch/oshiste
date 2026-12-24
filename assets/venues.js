/* 推しステ — 主要会場遠征ガイド (venues.html)
 * data/venue_guides.json(20会場)を読み、地域フィルターを処理する（日本語専用）。
 * - 表示文字列はすべてレコードの *Ja フィールドを使う。
 * - 地図リンクは公式住所(addressJa)＋会場名(nameJa)で作る Google Maps 検索リンク。
 * - サーバーへ送る値はない。
 */
(function () {
  "use strict";

  var DATA_URL = "data/venue_guides.json";
  var MAP_SEARCH = "https://www.google.com/maps/search/?api=1&query=";

  var STR = {

    docTitle: "推しステ · 主要会場遠征ガイド20会場",
    metaDesc: "京セラドーム大阪・東京ドーム・Kアリーナ横浜・日本武道館・GMOアリーナさいたまなど主要20会場の最寄駅・出口・徒歩時間、コインロッカー・荷物預かり、入退場のヒントを公式案内で確認した遠征ガイド。",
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
    linkAccess: "公式アクセスページ ↗",
    linkOfficial: "公式サイト ↗",
    linkMap: "📍 Googleマップ",
    verified: "公式確認",
    sources: function (n) { return "出典 " + n + "件"; },
    empty: "この地域に該当する会場がありません。",
    error: "会場ガイドを読み込めなかったよ。通信状況を確認して、もう一度試してね。"
  
  };

  var state = { lang: "ja", region: "all", venues: [], loaded: false };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function pick(obj, base) {
    if (!obj) return "";
    var v = obj[base + "Ja"];
    if (v === null || v === undefined) return "";
    return String(v);
  }
  function cur() { return STR; }
  function bucket(group) {
    // 大阪・関西（大阪10＋神戸1）／東京・首都圏（東京・横浜・埼玉・千葉）／名古屋・福岡
    if (group === "osaka" || group === "kansai") return "kansai";
    if (group === "tokyo" || group === "yokohama" || group === "saitama" || group === "chiba") return "shutoken";
    return "other";
  }
  function mapUrl(v) {
    var q = ((v.addressJa || "") + " " + (v.nameJa || "")).trim();
    if (!q) return "";
    return MAP_SEARCH + encodeURIComponent(q);
  }

  function applyLang() {
    document.documentElement.setAttribute("lang", "ja");
    document.documentElement.setAttribute("data-lang", "ja");
    document.title = STR.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", STR.metaDesc);
  }

  function stationRow(s, lang, tr) {
    var line = pick(s, "line");
    var station = pick(s, "station");
    var exit = pick(s, "exit");
    var walk = pick(s, "walk");
    if (!walk && s.walkMinutes) walk = "徒歩約" + s.walkMinutes + "分";
    var parts = [];
    if (line) parts.push('<span class="station-line">' + esc(line) + "</span>");
    if (station) parts.push('<span class="station-name">' + esc(station) + "</span>");
    if (exit) parts.push('<span class="station-exit">' + esc(exit) + "</span>");
    if (walk) parts.push('<span class="station-walk">' + esc(walk) + "</span>");
    if (!parts.length) return "";
    return '<li class="station-row">' + parts.join("") + "</li>";
  }

  function renderCard(v, lang, tr) {
    var name = pick(v, "name") || v.nameJa || "";
    var alias = pick(v, "alias");
    var area = pick(v, "area");
    var address = pick(v, "address");
    var summary = pick(v, "accessSummary");
    var b = bucket(v.group);
    var regionLbl = b === "kansai" ? tr.regionKansai : (b === "shutoken" ? tr.regionShutoken : tr.regionOther);
    var regionCls = b === "kansai" ? "pill-osaka" : (b === "shutoken" ? "pill-tokyo" : "pill-other");

    var stations = Array.isArray(v.stations) ? v.stations : [];
    var stationHtml = stations.map(function (s) { return stationRow(s, lang, tr); }).join("");
    var stationNote = pick(v, "stationNote");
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
      var txt = it.ja;
      return txt ? "<li>" + esc(txt) + "</li>" : "";
    }).join("");
    var lockerHtml = '<div class="locker-box' + lkCls + '">' +
      '<p class="locker-summary"><span class="pill pill-area">' + esc(lkBadge) + "</span> " + esc(pick(lk, "summary")) + "</p>" +
      (lkItems ? '<ul class="locker-items">' + lkItems + "</ul>" : "") + "</div>";

    var tips = v.tips || {};
    var entry = tips.entryJa || [];
    var exit = tips.exitJa || [];
    function tipList(arr, cls) {
      return '<ul class="bullet-list ' + cls + '">' + arr.map(function (t) {
        return "<li>" + esc(t) + "</li>";
      }).join("") + "</ul>";
    }
    var tipsHtml = '<div class="tips-grid">' +
      (entry.length ? '<div class="tip-box"><h4>' + esc(tr.tipEntry) + "</h4>" + tipList(entry, "") + "</div>" : "") +
      (exit.length ? '<div class="tip-box"><h4>' + esc(tr.tipExit) + "</h4>" + tipList(exit, "mint") + "</div>" : "") +
      "</div>";

    var stay = pick(v, "stayLink");
    var stayHtml = stay ? '<div class="stay-box"><span class="stay-lbl">' + esc(tr.stayTitle) + "</span>" + esc(stay) + "</div>" : "";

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
    var lang = "ja";
    var tr = STR;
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
    state.lang = "ja";
    applyLang();
    bind();
    load();
  }

  if (typeof window !== "undefined") {
    window.VenuesCore = { STR: STR, esc: esc, pick: pick, bucket: bucket, mapUrl: mapUrl };
  }
  if (typeof document === "undefined" || !document.getElementById) return;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
