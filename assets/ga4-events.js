/* 오시스테 — GA4 맞춤 이벤트 (G-G7CJCNWMYN) 공용 스크립트 (2026-12-27 · 유키 SEO·GA4 P1)
 *
 * - gtag 로더(googletagmanager.com/gtag/js?id=G-G7CJCNWMYN)가 있는 공개 페이지에만 <script defer> 로 싣는다.
 *   JA 리다이렉트 스텁(index-ja · idol-stay-ja · rookies-ja · venues-ja · osaka-today-ja)에는 넣지 않는다.
 * - typeof window.gtag === "function" 안전 가드 아래에서만 보낸다 — gtag 가 없으면 조용히 아무것도 하지 않는다.
 * - 모든 이벤트에 site_language("ko" | "ja") · page_name 을 붙인다.
 *   page_view 의 site_language 는 각 페이지 <head> 의 gtag('config', …, { site_language }) 가 싣는다.
 * - 서버로 보내는 것은 GA4(gtag) 이벤트뿐이다. 링크 주소는 해시를 뺀 URL·호스트·버튼 문구까지만 보낸다.
 *
 * 맞춤 이벤트:
 *   stay_outbound_click  Airbnb · 라이브 주변 추천 숙소 · 제휴(호텔·교통·eSIM) 링크 클릭
 *   ticket_click         LivePocket · TicketDive · TIGET 등 티켓 클릭
 *   team_popup_open      팀 프로필 모달 열기 (team-card.js 가 보내는 oshiste:team-card-open)
 *   language_toggle      KO/JA 언어 전환 (site_language = 전환 후 언어)
 *   x_share_click        𝕏 공유 버튼 클릭
 *   search_use           검색어 입력 (800ms 디바운스)
 *   filter_use           필터 칩 · 원탭 칩 · 월 탭 · 필터 시트 변경
 *   event_deeplink_open  ?event= / ?team= 딥링크 진입
 */
(function (global) {
  "use strict";
  if (!global || !global.document) return;

  var EVENT_NAMES = [
    "stay_outbound_click", "ticket_click", "team_popup_open", "language_toggle",
    "x_share_click", "search_use", "filter_use", "event_deeplink_open"
  ];

  /* 티켓 사이트 — 호스트 → 표시 이름 */
  var TICKET_SITES = {
    "livepocket.jp": "LivePocket",
    "ticketdive.com": "TicketDive",
    "t-dv.com": "TicketDive",
    "tiget.net": "TIGET",
    "eplus.jp": "eplus",
    "l-tike.com": "LawsonTicket",
    "ticket.pia.jp": "TicketPIA",
    "zaiko.io": "ZAIKO",
    "ticketbook.net": "ticketbook",
    "ticketbook.jp": "ticketbook",
    "cnplayguide.com": "CNPlayGuide",
    "ticket.rakuten.co.jp": "RakutenTicket",
    "ticket.yahoo.co.jp": "YahooTicket",
    "passmarket.yahoo.co.jp": "PassMarket",
    "teket.jp": "teket",
    "peatix.com": "Peatix",
    "eventbrite.com": "Eventbrite"
  };

  /* 숙소 · 제휴 호스트 (호텔·교통 패스·eSIM 포함 — 공연 카드 사이 제휴 스트립) */
  var STAY_HOSTS = [
    "airbnb.co.kr", "airbnb.jp", "airbnb.com", "airbnb.com.au", "airbnb.ca", "airbnb.co.uk",
    "klook.com", "tp.media", "tpx.lu", "pxf.io", "agoda.com", "booking.com", "trip.com",
    "hotels.com", "expedia.co.jp", "jalan.net", "ikyu.com"
  ];
  var SHARE_HOSTS = ["twitter.com", "x.com"];

  function has(obj, key) {
    return Object.prototype.hasOwnProperty.call(obj, key);
  }

  function merge(a, b) {
    var out = {};
    var k;
    for (k in a) if (has(a, k)) out[k] = a[k];
    for (k in b) if (has(b, k)) out[k] = b[k];
    return out;
  }

  function normalizeHost(host) {
    return String(host || "").toLowerCase().replace(/^www\./, "");
  }

  function matchHost(host, domains) {
    for (var i = 0; i < domains.length; i++) {
      var d = domains[i];
      if (host === d) return d;
      if (host.length > d.length && host.slice(-(d.length + 1)) === "." + d) return d;
    }
    return "";
  }

  function hostOf(href) {
    var s = String(href || "").trim();
    if (!s) return "";
    try {
      if (typeof global.URL === "function") {
        var base = (global.location && global.location.href) || undefined;
        return normalizeHost(new global.URL(s, base).hostname);
      }
    } catch (e) { /* 아래 정규식 폴백 */ }
    var m = s.match(/^(?:https?:)?\/\/([^\/?#:]+)/i);
    return m ? normalizeHost(m[1]) : "";
  }

  function ticketSiteOf(host) {
    if (!host) return "";
    for (var domain in TICKET_SITES) {
      if (!has(TICKET_SITES, domain)) continue;
      if (host === domain || (host.length > domain.length && host.slice(-(domain.length + 1)) === "." + domain)) {
        return TICKET_SITES[domain];
      }
    }
    return "";
  }

  /* 지금 화면의 언어 — 각 페이지가 html[data-lang] 을 바꾸므로 그 값을 먼저 본다. */
  function currentLang() {
    try {
      var de = global.document && global.document.documentElement;
      var dl = de ? (de.getAttribute("data-lang") || de.getAttribute("lang")) : "";
      if (dl === "ja" || dl === "ko") return dl;
    } catch (e) { /* ignore */ }
    try {
      if (global.__oshBootLang === "ja" || global.__oshBootLang === "ko") return global.__oshBootLang;
      var L = global.OshisteLang;
      if (L) {
        var q = L.queryLang ? L.queryLang() : "";
        if (q === "ja" || q === "ko") return q;
        var s = L.saved ? L.saved() : "";
        if (s === "ja" || s === "ko") return s;
        var b = L.browser ? L.browser() : "";
        if (b === "ja" || b === "ko") return b;
      }
    } catch (e) { /* ignore */ }
    return "ko";
  }

  function pageName() {
    try {
      var p = (global.location && global.location.pathname) || "/";
      var last = p.split("/").pop();
      return last || "index.html";
    } catch (e) { return ""; }
  }

  /* 모든 맞춤 이벤트의 단일 출구 — gtag 가 함수일 때만 보낸다. */
  function send(name, params) {
    if (typeof global.gtag !== "function") return false;
    var payload = { site_language: currentLang(), page_name: pageName() };
    if (params) {
      for (var k in params) {
        if (!has(params, k)) continue;
        var v = params[k];
        if (v === undefined || v === null || v === "") continue;
        payload[k] = v;
      }
    }
    try {
      global.gtag("event", name, payload);
      return true;
    } catch (e) {
      return false;
    }
  }

  function classAttr(el) {
    var c = el && el.className;
    if (typeof c === "string") return " " + c + " ";
    if (c && typeof c.baseVal === "string") return " " + c.baseVal + " ";
    return " ";
  }

  function textOf(el, max) {
    var s = "";
    try { s = String((el && el.textContent) || "").replace(/\s+/g, " ").trim(); } catch (e) { /* ignore */ }
    if (s.length > max) s = s.slice(0, max);
    return s;
  }

  function contextOf(a) {
    var out = {};
    try {
      if (!a || !a.closest) return out;
      var card = a.closest(".ticket, .ev-card, .rk-card");
      if (card) {
        var id = card.getAttribute("data-id") || card.getAttribute("data-event") || "";
        if (id) out.event_id = String(id).slice(0, 80);
        var cat = card.getAttribute("data-cat") || card.getAttribute("data-kind") || "";
        if (cat) out.event_category = String(cat).slice(0, 30);
      }
      var strip = a.closest("[data-aff-strip]");
      if (strip) out.affiliate_strip = String(strip.getAttribute("data-aff-strip") || "").slice(0, 30);
      var sheet = a.closest("#filter-sheet");
      if (sheet) out.placement = "filter_sheet";
    } catch (e) { /* ignore */ }
    return out;
  }

  /* 링크 1개 → {name, params} 또는 null */
  function classifyAnchor(a) {
    if (!a || !a.getAttribute) return null;
    var href = String(a.getAttribute("href") || "").trim();
    if (!href || href.charAt(0) === "#" || /^javascript:/i.test(href)) return null;
    var cls = classAttr(a);
    var host = hostOf(href);
    var base = {
      link_url: href.split("#")[0].slice(0, 300),
      link_host: host,
      link_text: textOf(a, 60)
    };
    var ctx = contextOf(a);

    /* 1) 𝕏 공유 */
    var shareHost = matchHost(host, SHARE_HOSTS);
    if (cls.indexOf(" btn-x-share ") >= 0 || (a.id && a.id === "share-x") ||
        (shareHost && /\/intent\/(tweet|post)/i.test(href))) {
      base.share_surface = cls.indexOf(" btn-x-share ") >= 0 ? "card"
        : ((a.id === "share-x") ? "planner" : "other");
      return { name: "x_share_click", params: merge(base, ctx) };
    }

    /* 2) 티켓 — 티켓 버튼·이벤트 정보 칩·티켓 사이트 링크 */
    var ticketSite = ticketSiteOf(host);
    if (cls.indexOf(" btn-ticket ") >= 0 || cls.indexOf(" ticket-chip ") >= 0 || ticketSite) {
      base.ticket_site = ticketSite || "unknown";
      if (cls.indexOf(" btn-ticket ") >= 0) base.link_kind = "ticket_button";
      else if (cls.indexOf(" ticket-chip ") >= 0) base.link_kind = "event_info_chip";
      else base.link_kind = "official_link";
      return { name: "ticket_click", params: merge(base, ctx) };
    }

    /* 3) 제휴(호텔·교통 패스·eSIM) — 카드 사이 인라인 제휴 스트립 */
    if (cls.indexOf(" aff-btn ") >= 0 || a.getAttribute("data-aff")) {
      base.link_kind = "affiliate";
      base.affiliate_key = String(a.getAttribute("data-aff") || "").slice(0, 30);
      return { name: "stay_outbound_click", params: merge(base, ctx) };
    }

    /* 4) Airbnb · 추천 숙소 · 주변 검색 · 객실 링크 */
    var stayHost = matchHost(host, STAY_HOSTS);
    if (cls.indexOf(" btn-airbnb ") >= 0 || cls.indexOf(" nook-search-btn ") >= 0 ||
        cls.indexOf(" mini-room-link ") >= 0 || stayHost) {
      base.link_kind = cls.indexOf(" nook-direct ") >= 0 ? "nook_room_direct"
        : cls.indexOf(" nook-search-btn ") >= 0 ? "nook_search"
        : cls.indexOf(" mini-room-link ") >= 0 ? "nook_room"
        : host.indexOf("airbnb.") === 0 ? "airbnb" : "stay_affiliate";
      return { name: "stay_outbound_click", params: merge(base, ctx) };
    }
    return null;
  }

  /* 필터 컨트롤 클릭 → {filter_type, filter_value} 또는 null */
  function classifyFilter(target) {
    if (!target || !target.closest) return null;
    var el;
    if ((el = target.closest("[data-clear-kind]"))) {
      var kind = String(el.getAttribute("data-clear-kind") || "");
      var val = String(el.getAttribute("data-clear-value") || "");
      return { filter_type: kind === "reset" ? "reset" : "remove_" + kind, filter_value: val.slice(0, 40) };
    }
    if (target.closest("#sheet-apply")) return { filter_type: "sheet_apply", filter_value: "apply" };
    if (target.closest("#sheet-reset")) return { filter_type: "reset", filter_value: "all" };
    if ((el = target.closest("#cat-filters [data-cat], button[data-cat]"))) {
      return { filter_type: "category", filter_value: String(el.getAttribute("data-cat") || "all").slice(0, 30) };
    }
    if ((el = target.closest("#region-filters [data-region], button[data-region]"))) {
      return { filter_type: "region", filter_value: String(el.getAttribute("data-region") || "all").slice(0, 30) };
    }
    if ((el = target.closest("#format-filters [data-format], button[data-format]"))) {
      return { filter_type: "format", filter_value: String(el.getAttribute("data-format") || "").slice(0, 30) };
    }
    if ((el = target.closest("#quick-filters [data-quick], button[data-quick]"))) {
      return { filter_type: "quick", filter_value: String(el.getAttribute("data-quick") || "").slice(0, 30) };
    }
    if ((el = target.closest("[data-region-filter]"))) {
      return { filter_type: "region", filter_value: String(el.getAttribute("data-region-filter") || "all").slice(0, 30) };
    }
    if ((el = target.closest(".month-tab[data-month], [data-month-tab]"))) {
      var mv = el.getAttribute("data-month");
      if (mv === null || mv === undefined) mv = el.getAttribute("data-month-tab");
      return { filter_type: "month", filter_value: (mv === null || mv === undefined || mv === "") ? "all" : String(mv).slice(0, 10) };
    }
    if ((el = target.closest("#auto-toggle"))) {
      return { filter_type: "auto_toggle", filter_value: String(el.getAttribute("aria-checked") || el.getAttribute("aria-pressed") || "toggle") };
    }
    if ((el = target.closest("#user-toggle"))) {
      return { filter_type: "user_toggle", filter_value: String(el.getAttribute("aria-checked") || el.getAttribute("aria-pressed") || "toggle") };
    }
    if (target.closest("#fav-toggle")) return { filter_type: "favorites", filter_value: "toggle" };
    if (target.closest("#pill-preset-osaka-chika-today")) {
      return { filter_type: "preset", filter_value: "osaka-chika-today" };
    }
    return null;
  }

  function queryParam(name) {
    try {
      var search = (global.location && global.location.search) || "";
      if (!search) return "";
      var parts = search.replace(/^\?/, "").split("&");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split("=");
        if (decodeURIComponent(kv[0] || "") === name) {
          return decodeURIComponent((kv[1] || "").replace(/\+/g, " "));
        }
      }
    } catch (e) { /* ignore */ }
    return "";
  }

  function fireDeeplinkOpen() {
    var evId = String(queryParam("event") || "").trim();
    var team = String(queryParam("team") || "").trim();
    if (!evId && !team) return;
    var params = { deeplink_type: evId ? "event" : "team" };
    if (evId) params.event_id = evId.slice(0, 80);
    if (team) params.team_name = team.slice(0, 60);
    send("event_deeplink_open", params);
  }

  var searchTimer = null;

  function onDocumentClick(ev) {
    var t = ev && ev.target;
    if (!t || !t.closest) return;
    var langBtn = t.closest("#lang-toggle, .lang-btn");
    if (langBtn) {
      var from = currentLang();
      if (typeof global.setTimeout === "function") {
        global.setTimeout(function () {
          var to = currentLang();
          send("language_toggle", { site_language: to, language_from: from, language_to: to });
        }, 60);
      }
      return;
    }
    var filter = classifyFilter(t);
    if (filter) {
      send("filter_use", filter);
      return;
    }
    var a = t.closest("a[href]");
    if (a) {
      var hit = classifyAnchor(a);
      if (hit) send(hit.name, hit.params);
    }
  }

  function onInput(ev) {
    var t = ev && ev.target;
    if (!t || t.id !== "search") return;
    if (ev && ev.isTrusted === false) return;
    if (searchTimer) global.clearTimeout(searchTimer);
    searchTimer = global.setTimeout(function () {
      searchTimer = null;
      var v = String(t.value || "").replace(/\s+/g, " ").trim();
      if (!v) return;
      send("search_use", { search_term: v.slice(0, 50), search_length: v.length });
    }, 800);
  }

  function onTeamOpen(ev) {
    var name = "";
    try { name = String((ev && ev.detail && ev.detail.name) || "").trim(); } catch (e) { /* ignore */ }
    if (!name) return;
    send("team_popup_open", { team_name: name.slice(0, 60) });
  }

  function init() {
    var doc = global.document;
    try {
      doc.addEventListener("click", onDocumentClick, true);
      doc.addEventListener("input", onInput, true);
      doc.addEventListener("oshiste:team-card-open", onTeamOpen, false);
    } catch (e) { /* ignore */ }
    var runDeeplink = function () { try { fireDeeplinkOpen(); } catch (e) { /* ignore */ } };
    try {
      if (doc.readyState === "loading" && doc.addEventListener) doc.addEventListener("DOMContentLoaded", runDeeplink);
      else global.setTimeout(runDeeplink, 0);
    } catch (e) { /* ignore */ }
  }

  global.OshisteGA4 = {
    EVENT_NAMES: EVENT_NAMES,
    event: send,
    currentLang: currentLang,
    pageName: pageName,
    hostOf: hostOf,
    ticketSiteOf: ticketSiteOf,
    classifyAnchor: classifyAnchor,
    classifyFilter: classifyFilter,
    fireDeeplinkOpen: fireDeeplinkOpen
  };

  init();
})(typeof window !== "undefined" ? window : this);
