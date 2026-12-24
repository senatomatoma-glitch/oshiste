/* 推しステ — 🔥 注目公演 TOP 10 (top.html)
 * data/oshiste_top10.json（公開ルールで自動選定された10件）を読み込んで描画する（日本語専用）。
 * - スコアは会場規模・公式フェスティバル・直近度だけで計算した値（再生数・販売数なし）。
 * - ❤️ 応援状態はブラウザの localStorage(top:cheer:v1) にだけ保存し、サーバーへは送らない。
 */
(function () {
  "use strict";

  var DATA_URL = "data/oshiste_top10.json";
  var CHEER_KEY = "top:cheer:v1";
  // ★ お気に入り — idol-stay.html・planner.html と同じ fav:<id> キーを共有する。
  var FAV_PREFIX = "fav:";
  var JST_OFFSET_MS = 9 * 60 * 60 * 1000;
  var DAY_MS = 24 * 60 * 60 * 1000;

  var WDAYS = {
    ja: ["日", "月", "火", "水", "木", "金", "土"]
  };

  var STR = {

    docTitle: "推しステ · 🔥 注目公演 TOP 10",
    metaDesc: "推しステ編集部ピック・これからの大型公演TOP 10。会場規模・公式フェスティバル・直近度だけで公開ルールの点数を付けて選び、❤️応援ボタンで自分の遠征リストに残せます。",
    ariaLang: "言語切替",
    criteriaTitle: "📐 選定基準を見る — 架空の再生数なし",
    criteriaLbl: "公開ルール基準",
    criteriaCount: function (n, total) { return "候補" + total + "件のうち上位" + n + "件"; },
    rank: "RANK",
    score: function (n) { return "スコア " + n; },
    festival: "公式フェスティバル",
    dateLbl: "日程",
    venueLbl: "会場",
    timeLbl: "時間",
    allDates: "全日程",
    cheer: "🤍 応援する",
    cheered: "❤️ 応援した",
    cheerAria: function (name) { return name + "を応援する"; },
    fav: "☆ 保存",
    faved: "★ 保存",
    favMulti: function (n) { return "☆ 保存 " + n + "日程"; },
    favedMulti: function (n) { return "★ 保存 " + n + "日程"; },
    favAria: function (name) { return name + "を保存する"; },
    favAriaOn: function (name) { return name + "の保存を解除"; },
    favAriaMulti: function (name, n) { return name + " 日程" + n + "件をすべて保存する"; },
    favAriaMultiOn: function (name, n) { return name + " 日程" + n + "件をすべて保存解除"; },
    schedules: "🎤 公演日程で見る",
    guide: "🏟️ 会場ガイド",
    map: "📍 地図",
    official: "🔗 公式情報 ↗",
    note: "公開ルールの点数・再生数ではありません",
    today: "今日",
    ongoing: "開催中",
    ended: "終了",
    dday: function (n) { return "D-" + n; },
    error: "注目公演の情報を読み込めなかったよ。通信状況を確認して、もう一度試してね。",
    empty: "今は紹介できる注目公演がありません。"
  
  };

  var state = { lang: "ja", doc: null, events: [], cheers: {}, today: "" };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function parseYmd(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
    if (!m) return null;
    return { y: +m[1], m: +m[2], d: +m[3] };
  }
  function jstTodayStr(nowMs) {
    var d = new Date((nowMs || Date.now()) + JST_OFFSET_MS);
    return d.getUTCFullYear() + "-" + pad2(d.getUTCMonth() + 1) + "-" + pad2(d.getUTCDate());
  }
  function daysBetween(fromYmd, toYmd) {
    var a = parseYmd(fromYmd), b = parseYmd(toYmd);
    if (!a || !b) return null;
    return Math.round((Date.UTC(b.y, b.m - 1, b.d) - Date.UTC(a.y, a.m - 1, a.d)) / DAY_MS);
  }
  function formatDate(iso) {
    var p = parseYmd(iso);
    if (!p) return "";
    var dow = new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay();
    return p.y + "." + p.m + "." + p.d + "（" + WDAYS.ja[dow] + "）";
  }
  function formatRange(start, end) {
    var s = formatDate(start);
    var e = formatDate(end || start);
    if (!s) return "";
    if (s === e) return s;
    // 同じ年・同じ月なら終了日を短く: 2026.12.26（土）– 27（日）
    var ps = parseYmd(start), pe = parseYmd(end || start);
    if (ps && pe && ps.y === pe.y && ps.m === pe.m) {
      var wd = WDAYS.ja[new Date(Date.UTC(pe.y, pe.m - 1, pe.d)).getUTCDay()];
      return s + " – " + pe.d + "（" + wd + "）";
    }
    return s + " – " + e;
  }
  function ddayInfo(start, end, todayStr, tr) {
    var d = daysBetween(todayStr, start);
    if (d === null) return "";
    if (d > 0) return tr.dday(d);
    var e = daysBetween(todayStr, end || start);
    if (e !== null && e >= 0) return d === 0 ? tr.today : tr.ongoing;
    return tr.ended;
  }

  function cur() { return STR; }
  function readCheers() {
    try {
      var raw = localStorage.getItem(CHEER_KEY);
      var obj = raw ? JSON.parse(raw) : {};
      if (!obj || typeof obj !== "object" || Array.isArray(obj)) return {};
      var out = {};
      Object.keys(obj).forEach(function (k) { if (obj[k]) out[k] = 1; });
      return out;
    } catch (e) { return {}; }
  }
  function writeCheers() {
    try { localStorage.setItem(CHEER_KEY, JSON.stringify(state.cheers)); } catch (e) {}
  }

  /* ★ お気に入り — fav:<id>（localStorage 値 "1"）共有ヘルパー */
  function favKey(id) { return FAV_PREFIX + String(id || ""); }
  function favIdsForEvent(ev) {
    var out = [], seen = {};
    function push(x) {
      var s = String(x == null ? "" : x).trim();
      if (!s || seen[s]) return;
      seen[s] = true;
      out.push(s);
    }
    if (ev && Array.isArray(ev.dates) && ev.dates.length) {
      ev.dates.forEach(function (d) { if (d && d.eventId) push(d.eventId); });
    }
    if (ev && ev.eventId) push(ev.eventId);
    return out;
  }
  function readFavId(id) {
    try { return localStorage.getItem(favKey(id)) === "1"; } catch (e) { return false; }
  }
  function writeFavId(id, on) {
    try {
      if (on) localStorage.setItem(favKey(id), "1");
      else localStorage.removeItem(favKey(id));
    } catch (e) {}
  }
  function favStateForIds(ids) {
    var list = ids || [], on = 0;
    list.forEach(function (id) { if (readFavId(id)) on += 1; });
    return { total: list.length, count: on, on: list.length > 0 && on === list.length, some: on > 0 };
  }
  function favLabelFor(tr, n, on) {
    if (n > 1) return on ? tr.favedMulti(n) : tr.favMulti(n);
    return on ? tr.faved : tr.fav;
  }
  function favAriaFor(tr, name, n, on) {
    if (n > 1) return on ? tr.favAriaMultiOn(name, n) : tr.favAriaMulti(name, n);
    return on ? tr.favAriaOn(name) : tr.favAria(name);
  }

  function applyLang() {
    document.documentElement.setAttribute("lang", "ja");
    document.documentElement.setAttribute("data-lang", "ja");
    document.title = STR.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", STR.metaDesc);
    var cs = document.querySelector("#criteria summary");
    if (cs) cs.textContent = STR.criteriaTitle;
  }

  /* 公開ルールのスコアが「なぜこの点数か」を一行で: 120 + 25 = 145 */
  function scoreParts(ev) {
    var tierBase = { 5: 120, 4: 95, 3: 70, 2: 55, 1: 30 }[ev.tier] || 30;
    var parts = [tierBase];
    if (ev.festival) parts.push(25);
    var d = Number(ev.daysUntil);
    if (d <= 14) parts.push(25);
    else if (d <= 30) parts.push(20);
    else if (d <= 60) parts.push(12);
    else if (d <= 90) parts.push(6);
    return parts;
  }

  function renderCriteria() {
    var box = document.getElementById("criteria-body");
    if (!box) return;
    var tr = cur();
    var doc = state.doc || {};
    var list = doc.criteriaJa || [];
    var html = '<p class="criteria-lbl">' + esc(tr.criteriaLbl) +
      (doc.candidates ? " · " + esc(tr.criteriaCount(state.events.length, doc.candidates)) : "") + "</p><ol>";
    list.forEach(function (line) { html += "<li>" + esc(line) + "</li>"; });
    html += "</ol>";
    box.innerHTML = html;
  }

  function renderCard(ev) {
    var tr = cur();
    var name = ev.artistJa || "";
    var tour = ev.tourJa || "";
    var venue = ev.venueJa || "";
    var region = ev.regionJa || "";
    var tier = ev.tierJa || "";
    var reasons = ev.reasonsJa || [];
    var cheerId = ev.eventId || "";
    var on = !!state.cheers[cheerId];
    var favIds = favIdsForEvent(ev);
    var favState = favStateForIds(favIds);
    var favOn = favState.on;
    var favLabel = favLabelFor(tr, favIds.length, favOn);
    var favAria = favAriaFor(tr, name, favIds.length, favOn);
    var dd = ddayInfo(ev.start, ev.end, state.today, tr);
    var dCls = dd === tr.ended ? "" : " pill-dday";

    var dates = Array.isArray(ev.dates) && ev.dates.length ? ev.dates : [{ start: ev.start, end: ev.end, venueJa: ev.venueJa, guideSlug: ev.guideSlug }];
    var dateListHtml = "";
    if (dates.length > 1) {
      dateListHtml = '<ul class="dates-list">' + dates.map(function (d) {
        var vn = d.venueJa || "";
        var g = d.guideSlug ? ' <a href="venues.html#' + esc(d.guideSlug) + '">' + esc(tr.guide.replace(/^🏟️\s*/, "🏟️ ")) + "</a>" : "";
        return '<li><span class="d-date">' + esc(formatRange(d.start, d.end)) + "</span><span>" + esc(vn) + "</span>" + g + "</li>";
      }).join("") + "</ul>";
    }

    var actions = [
      '<button type="button" class="cheer-btn" data-cheer="' + esc(cheerId) + '" aria-pressed="' + (on ? "true" : "false") + '" aria-label="' + esc(tr.cheerAria(name)) + '">' +
        (on ? esc(tr.cheered) : esc(tr.cheer)) + "</button>",
      '<button type="button" class="fav-btn' + (favOn ? " on" : "") + '" data-fav-toggle="' + esc(cheerId) + '" aria-pressed="' + (favOn ? "true" : "false") + '" aria-label="' + esc(favAria) + '" title="' + esc(favAria) + '">' + esc(favLabel) + "</button>",
      '<a class="top-link" href="idol-stay.html">' + esc(tr.schedules) + "</a>"
    ];
    if (ev.guideSlug) actions.push('<a class="top-link guide" href="venues.html#' + esc(ev.guideSlug) + '">' + esc(tr.guide) + "</a>");
    if (ev.map) actions.push('<a class="top-link map" href="' + esc(ev.map) + '" target="_blank" rel="noopener noreferrer">' + esc(tr.map) + "</a>");
    if (ev.detailUrl) actions.push('<a class="top-link" href="' + esc(ev.detailUrl) + '" target="_blank" rel="noopener noreferrer">' + esc(tr.official) + "</a>");

    var parts = scoreParts(ev).join(" + ");

    return '<article class="top-card' + (on ? " cheered" : "") + (favOn ? " faved" : "") + '" data-event="' + esc(cheerId) + '">' +
      '<div class="top-head">' +
        '<div class="rank-badge"><small>' + esc(tr.rank) + "</small>" + esc(ev.rank) + "</div>" +
        '<div class="top-headmain">' +
          '<div class="top-pills">' +
            (tier ? '<span class="pill pill-tier">' + esc(tier) + "</span>" : "") +
            (ev.festival ? '<span class="pill pill-fest">' + esc(tr.festival) + "</span>" : "") +
            (dd ? '<span class="pill' + dCls + '">' + esc(dd) + "</span>" : "") +
            '<span class="pill pill-score" title="' + esc(parts) + '">' + esc(tr.score(ev.score)) + "</span>" +
          "</div>" +
          '<h2 class="top-artist">' + esc(name) + "</h2>" +
          (tour ? '<p class="top-tour">' + esc(tour) + "</p>" : "") +
        "</div>" +
      "</div>" +
      '<div class="top-body">' +
        '<div class="top-facts">' +
          '<div class="fact"><span class="fact-key">' + esc(tr.dateLbl) + '</span><span class="fact-val mono">' + esc(formatRange(ev.start, ev.end)) + "</span>" + dateListHtml + "</div>" +
          '<div class="fact"><span class="fact-key">' + esc(tr.venueLbl) + '</span><span class="fact-val">' + esc(venue) + (region ? " · " + esc(region) : "") + "</span></div>" +
          (ev.t0 ? '<div class="fact"><span class="fact-key">' + esc(tr.timeLbl) + '</span><span class="fact-val mono">START ' + esc(ev.t0) + "</span></div>" : "") +
        "</div>" +
        (reasons.length ? '<div class="reasons">' + reasons.map(function (r) { return '<span class="reason">' + esc(r) + "</span>"; }).join("") + "</div>" : "") +
        '<div class="top-actions">' + actions.join("") + "</div>" +
        '<p class="top-note">' + esc(tr.note) + " · " + esc(parts) + " = " + esc(ev.score) + "</p>" +
      "</div>" +
      "</article>";
  }

  function updateCheerUi() {
    var count = Object.keys(state.cheers).length;
    var st = document.getElementById("stat-cheer");
    if (st) st.textContent = String(count);
    var tr = cur();
    state.events.forEach(function (ev) {
      var id = ev.eventId || "";
      var on = !!state.cheers[id];
      var btn = document.querySelector('.cheer-btn[data-cheer="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]');
      if (btn) {
        btn.setAttribute("aria-pressed", on ? "true" : "false");
        btn.textContent = on ? tr.cheered : tr.cheer;
      }
      var card = btn && btn.closest ? btn.closest(".top-card") : null;
      if (card) card.classList.toggle("cheered", on);
    });
  }

  function updateFavUi() {
    var tr = cur();
    state.events.forEach(function (ev) {
      var id = ev.eventId || "";
      var card = document.querySelector('.top-card[data-event="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]');
      if (!card) return;
      var ids = favIdsForEvent(ev);
      var st = favStateForIds(ids);
      var name = ev.artistJa || "";
      var btn = card.querySelector(".fav-btn");
      if (!btn) return;
      var label = favLabelFor(tr, ids.length, st.on);
      var aria = favAriaFor(tr, name, ids.length, st.on);
      btn.textContent = label;
      btn.setAttribute("aria-pressed", st.on ? "true" : "false");
      btn.setAttribute("aria-label", aria);
      btn.setAttribute("title", aria);
      btn.classList.toggle("on", st.on);
      card.classList.toggle("faved", st.on);
    });
  }

  function toggleFavByEventId(eid) {
    var ev = null;
    for (var i = 0; i < state.events.length; i++) {
      if ((state.events[i].eventId || "") === eid) { ev = state.events[i]; break; }
    }
    if (!ev) return;
    var ids = favIdsForEvent(ev);
    if (!ids.length) return;
    var st = favStateForIds(ids);
    var next = !st.on;
    ids.forEach(function (id) { writeFavId(id, next); });
    updateFavUi();
  }

  function renderAll() {
    var box = document.getElementById("top-list");
    if (!box) return;
    if (!state.events.length) {
      box.innerHTML = '<p class="loading">' + esc(cur().empty) + "</p>";
      return;
    }
    box.innerHTML = state.events.map(renderCard).join("");
    updateCheerUi();
    updateFavUi();
    renderCriteria();
  }

  function toggleCheer(id) {
    if (!id) return;
    if (state.cheers[id]) delete state.cheers[id];
    else state.cheers[id] = 1;
    writeCheers();
    updateCheerUi();
  }

  function load() {
    var loading = document.getElementById("loading");
    var errorBox = document.getElementById("load-error");
    if (loading) loading.hidden = false;
    if (errorBox) errorBox.hidden = true;
    fetch(DATA_URL, { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (doc) {
        state.doc = doc || {};
        state.events = Array.isArray(state.doc.events) ? state.doc.events : [];
        if (loading) loading.hidden = true;
        var base = document.getElementById("stat-base");
        if (base) base.textContent = String(state.doc.today || "").slice(5).replace("-", ".");
        var cnt = document.getElementById("stat-count");
        if (cnt) cnt.textContent = String(state.events.length);
        renderCriteria();
        renderAll();
      })
      .catch(function () {
        if (loading) loading.hidden = true;
        if (errorBox) errorBox.hidden = false;
      });
  }

  function bind() {
    var list = document.getElementById("top-list");
    if (list) {
      list.addEventListener("click", function (e) {
        var favBtn = e.target && e.target.closest ? e.target.closest("[data-fav-toggle]") : null;
        if (favBtn) {
          toggleFavByEventId(favBtn.getAttribute("data-fav-toggle"));
          return;
        }
        var btn = e.target && e.target.closest ? e.target.closest("[data-cheer]") : null;
        if (!btn) return;
        toggleCheer(btn.getAttribute("data-cheer"));
      });
    }
    var retry = document.getElementById("retry-btn");
    if (retry) retry.addEventListener("click", load);
    window.addEventListener("storage", function (e) {
      if (!e || e.key === null || e.key === CHEER_KEY) {
        state.cheers = readCheers();
        updateCheerUi();
      }
      if (!e || e.key === null || String(e.key).indexOf(FAV_PREFIX) === 0) {
        updateFavUi();
      }
    });
  }

  function init() {
    state.lang = "ja";
    state.today = jstTodayStr(Date.now());
    state.cheers = readCheers();
    applyLang();
    bind();
    load();
  }

  if (typeof window !== "undefined") {
    window.TopCore = {
      STR: STR, esc: esc, pad2: pad2, parseYmd: parseYmd, jstTodayStr: jstTodayStr,
      daysBetween: daysBetween, formatDate: formatDate, formatRange: formatRange,
      ddayInfo: ddayInfo, scoreParts: scoreParts, WDAYS: WDAYS,
      FAV_PREFIX: FAV_PREFIX, favKey: favKey, favIdsForEvent: favIdsForEvent,
      favStateForIds: favStateForIds
    };
  }
  if (typeof document === "undefined" || !document.getElementById) return;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
