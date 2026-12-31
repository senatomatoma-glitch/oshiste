/* 오시스테 — 🔥 주목 공연 TOP 10 (top.html)
 * data/oshiste_top10.json(공개 규칙으로 자동 선정된 10건)을 읽어 렌더한다.
 * - 점수는 회장 규모·공식 페스티벌·임박도만으로 계산된 값이다(조회수·판매량 없음).
 * - ❤️ 응원 상태는 브라우저 localStorage(top:cheer:v1)에만 저장하고 서버로 보내지 않는다.
 */
(function () {
  "use strict";

  var DATA_URL = "data/oshiste_top10.json";
  var CHEER_KEY = "top:cheer:v1";
  // ★ 찜 — idol-stay.html · planner.html 과 같은 fav:<id> 키를 공유한다.
  var FAV_PREFIX = "fav:";
  var LANG_PREF = "pref:lang";
  var LANG_ALT = "oshiste_lang";
  var JST_OFFSET_MS = 9 * 60 * 60 * 1000;
  var DAY_MS = 24 * 60 * 60 * 1000;

  var WDAYS = {
    ko: ["일", "월", "화", "수", "목", "금", "토"],
    ja: ["日", "月", "火", "水", "木", "金", "土"]
  };

  var STR = {
    ko: {
      docTitle: "오시스테 · 🔥 주목 공연 TOP 10",
      metaDesc: "오시스테 에디터 픽 · 다가오는 대형 공연 TOP 10. 회장 규모·공식 페스티벌·임박도만으로 공개 규칙 점수를 매겨 선정하고, ❤️ 응원 버튼으로 내 원정 목록에 남겨요.",
      ariaLang: "언어 전환",
      criteriaTitle: "📐 선정 기준 보기 — 가짜 조회수 없음",
      criteriaLbl: "공개 규칙 기준",
      criteriaCount: function (n, total) { return "후보 " + total + "개 중 상위 " + n + "개"; },
      rank: "RANK",
      score: function (n) { return "점수 " + n; },
      festival: "공식 페스티벌",
      dateLbl: "날짜",
      venueLbl: "회장",
      timeLbl: "시간",
      allDates: "전체 일정",
      cheer: "🤍 응원하기",
      cheered: "❤️ 응원했어요",
      cheerAria: function (name) { return name + " 응원하기"; },
      fav: "☆ 찜",
      faved: "★ 찜",
      favMulti: function (n) { return "☆ 찜 " + n + "일정"; },
      favedMulti: function (n) { return "★ 찜 " + n + "일정"; },
      favAria: function (name) { return name + " 찜하기"; },
      favAriaOn: function (name) { return name + " 찜 해제"; },
      favAriaMulti: function (name, n) { return name + " 일정 " + n + "개 모두 찜하기"; },
      favAriaMultiOn: function (name, n) { return name + " 일정 " + n + "개 모두 찜 해제"; },
      schedules: "🎤 공연 일정에서 보기",
      guide: "🏟️ 회장 가이드",
      map: "📍 지도",
      official: "🔗 공식 정보 ↗",
      note: "공개 규칙 점수 · 조회수 아님",
      today: "오늘",
      ongoing: "개최 중",
      ended: "종료",
      dday: function (n) { return "D-" + n; },
      error: "주목 공연 정보를 불러오지 못했어. 인터넷 연결을 확인하고 다시 시도해 줘.",
      empty: "지금은 소개할 주목 공연이 없어요."
    },
    ja: {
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
    }
  };

  var state = { lang: "ko", doc: null, events: [], cheers: {}, today: "" };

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
  function formatDate(iso, lang) {
    var p = parseYmd(iso);
    if (!p) return "";
    var dow = new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay();
    var w = WDAYS[lang === "ja" ? "ja" : "ko"][dow];
    if (lang === "ja") return p.y + "." + p.m + "." + p.d + "（" + w + "）";
    return p.y + "." + p.m + "." + p.d + "(" + w + ")";
  }
  function formatRange(start, end, lang) {
    var s = formatDate(start, lang);
    var e = formatDate(end || start, lang);
    if (!s) return "";
    if (s === e) {
      if (lang === "ja") {
        var p = parseYmd(start);
        return p.y + "." + p.m + "." + p.d + "（" + WDAYS.ja[new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay()] + "）";
      }
      return s;
    }
    // 같은 해·같은 달이면 끝 날짜를 짧게: 2026.12.26(토) – 27(일)
    var ps = parseYmd(start), pe = parseYmd(end || start);
    if (ps && pe && ps.y === pe.y && ps.m === pe.m) {
      var wd = WDAYS[lang === "ja" ? "ja" : "ko"][new Date(Date.UTC(pe.y, pe.m - 1, pe.d)).getUTCDay()];
      if (lang === "ja") return s + " – " + pe.d + "（" + wd + "）";
      return s + " – " + pe.d + "(" + wd + ")";
    }
    return s + " – " + e;
  }
  function ddayInfo(start, end, todayStr, tr, endAt) {
    var d = daysBetween(todayStr, start);
    if (d === null) return "";
    if (d > 0) return tr.dday(d);
    var effEnd = end || start;
    // OSHISTE_OVERNIGHT — 자정 넘김 공연은 실제 종료 시각(endAt, JST)의 날짜로 판정
    if (endAt) {
      var ms = Date.parse(endAt);
      if (!isNaN(ms)) effEnd = jstTodayStr(ms);
    }
    var e = daysBetween(todayStr, effEnd);
    if (e !== null && e >= 0) return d === 0 ? tr.today : tr.ongoing;
    return tr.ended;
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

  /* ★ 찜 — fav:<id> (localStorage 값 "1") 공유 헬퍼 */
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
    var cs = document.querySelector("#criteria summary");
    if (cs) cs.textContent = tr.criteriaTitle;
  }

  /* 공개 규칙 점수에서 '무엇 때문에 이 점수인지'를 한 줄로: 120 + 25 = 145 */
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
    var lang = state.lang;
    var list = (lang === "ja" ? doc.criteriaJa : doc.criteriaKo) || [];
    var html = '<p class="criteria-lbl">' + esc(tr.criteriaLbl) +
      (doc.candidates ? " · " + esc(tr.criteriaCount(state.events.length, doc.candidates)) : "") + "</p><ol>";
    list.forEach(function (line) { html += "<li>" + esc(line) + "</li>"; });
    html += "</ol>";
    box.innerHTML = html;
  }

  function renderCard(ev) {
    var tr = cur();
    var lang = state.lang;
    var name = lang === "ja" ? (ev.artistJa || ev.artistKo) : (ev.artistKo || ev.artistJa);
    var tour = lang === "ja" ? (ev.tourJa || "") : (ev.tourKo || "");
    var venue = lang === "ja" ? (ev.venueJa || ev.venueKo) : (ev.venueKo || ev.venueJa);
    var region = lang === "ja" ? (ev.regionJa || "") : (ev.regionKo || "");
    var tier = lang === "ja" ? (ev.tierJa || "") : (ev.tierKo || "");
    var reasons = (lang === "ja" ? ev.reasonsJa : ev.reasonsKo) || [];
    var cheerId = ev.eventId || "";
    var on = !!state.cheers[cheerId];
    var favIds = favIdsForEvent(ev);
    var favState = favStateForIds(favIds);
    var favOn = favState.on;
    var favLabel = favLabelFor(tr, favIds.length, favOn);
    var favAria = favAriaFor(tr, name, favIds.length, favOn);
    var dd = ddayInfo(ev.start, ev.end, state.today, tr, ev.endAt);
    var dCls = dd === tr.ended ? "" : " pill-dday";

    var dates = Array.isArray(ev.dates) && ev.dates.length ? ev.dates : [{ start: ev.start, end: ev.end, venueKo: ev.venueKo, venueJa: ev.venueJa, guideSlug: ev.guideSlug }];
    var dateListHtml = "";
    if (dates.length > 1) {
      dateListHtml = '<ul class="dates-list">' + dates.map(function (d) {
        var vn = lang === "ja" ? (d.venueJa || d.venueKo) : (d.venueKo || d.venueJa);
        var g = d.guideSlug ? ' <a href="venues.html#' + esc(d.guideSlug) + '">' + esc(tr.guide.replace(/^🏟️\s*/, "🏟️ ")) + "</a>" : "";
        return '<li><span class="d-date">' + esc(formatRange(d.start, d.end, lang)) + "</span><span>" + esc(vn) + "</span>" + g + "</li>";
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
          '<div class="fact"><span class="fact-key">' + esc(tr.dateLbl) + '</span><span class="fact-val mono">' + esc(formatRange(ev.start, ev.end, lang)) + "</span>" + dateListHtml + "</div>" +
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
    var lang = state.lang;
    state.events.forEach(function (ev) {
      var id = ev.eventId || "";
      var card = document.querySelector('.top-card[data-event="' + (window.CSS && CSS.escape ? CSS.escape(id) : id) + '"]');
      if (!card) return;
      var ids = favIdsForEvent(ev);
      var st = favStateForIds(ids);
      var name = lang === "ja" ? (ev.artistJa || ev.artistKo) : (ev.artistKo || ev.artistJa);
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
    var lt = document.getElementById("lang-toggle");
    if (lt) {
      lt.addEventListener("click", function () {
        state.lang = state.lang === "ja" ? "ko" : "ja";
        writeLang(state.lang);
        applyLang();
        if (state.events.length) renderAll();
        else renderCriteria();
      });
    }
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
    state.lang = readLang();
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
