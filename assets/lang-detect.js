/* 오시스테 — 첫 화면에 보여 줄 언어 자동 판별 (oshiste.com 공용, 2026-12-26)
 *
 * 우선순위
 *   ① URL 의 ?lang=ja | ?lang=ko — 명시적 지정(예: @oshiste_jp 게시물의 일본어 진입 링크)
 *   ② 사용자가 KO/JA 토글로 고른 저장값 (localStorage: pref:lang · oshiste_lang · oshiste:board:lang)
 *   ③ 기기·브라우저 언어 (navigator.languages → navigator.language: ja* → ja, ko* → ko)
 *   ④ 기존 기본값 ko
 *
 * - 시간대(Asia/Tokyo 등)나 IP 는 보지 않는다. 오사카에 사는 한국어 기기 사용자(세나님처럼)를
 *   일본어로 바꾸지 않기 위해서다.
 * - ①로 판별한 값은 저장해 사이트 안 다른 페이지에서도 같은 언어를 쓰게 하고,
 *   주소창에서는 lang 파라미터만 뺀다. 그 뒤 사용자가 토글을 누르면 그 선택이 그대로 남는다.
 * - 이 파일은 어느 페이지에서도 먼저 로드된다. 로드되지 않아도 각 페이지는 기존 방식으로 동작한다.
 */
(function (global) {
  "use strict";

  var STORE_KEYS = ["pref:lang", "oshiste_lang", "oshiste:board:lang"];

  function normalize(value) {
    var v = String(value || "").toLowerCase();
    return v === "ja" || v === "ko" ? v : "";
  }

  function queryLang() {
    try {
      var search = (global.location && global.location.search) || "";
      if (!search) return "";
      var parts = search.replace(/^\?/, "").split("&");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split("=");
        if (decodeURIComponent(kv[0] || "") === "lang") {
          return normalize(decodeURIComponent((kv[1] || "").replace(/\+/g, " ")));
        }
      }
    } catch (e) { /* ignore */ }
    return "";
  }

  function dropQueryLang() {
    try {
      if (!global.history || typeof global.history.replaceState !== "function") return false;
      if (!global.URL || !global.location || !global.location.href) return false;
      var url = new global.URL(global.location.href);
      if (!url.searchParams.has("lang")) return true;
      url.searchParams.delete("lang");
      var next = url.pathname + (url.search ? url.search : "") + (url.hash || "");
      global.history.replaceState(global.history.state, "", next);
      return true;
    } catch (e) { return false; }
  }

  function save(lang) {
    lang = normalize(lang);
    if (!lang) return false;
    try {
      global.localStorage.setItem(STORE_KEYS[0], lang);
      global.localStorage.setItem(STORE_KEYS[1], lang);
      return true;
    } catch (e) { return false; }
  }

  function saved() {
    for (var i = 0; i < STORE_KEYS.length; i++) {
      try {
        var v = normalize(global.localStorage.getItem(STORE_KEYS[i]));
        if (v) return v;
      } catch (e) { /* ignore */ }
    }
    return "";
  }

  function browser() {
    try {
      var nav = global.navigator || {};
      var list = (nav.languages && nav.languages.length) ? nav.languages : [nav.language];
      for (var i = 0; i < list.length; i++) {
        var l = String(list[i] || "").toLowerCase();
        if (l.indexOf("ja") === 0) return "ja";
        if (l.indexOf("ko") === 0) return "ko";
      }
    } catch (e) { /* ignore */ }
    return "";
  }

  function detect() {
    var q = queryLang();
    if (q) {
      var kept = save(q);
      if (kept) dropQueryLang();
      return q;
    }
    var s = saved();
    if (s) return s;
    return browser() || "ko";
  }

  global.OshisteLang = {
    detect: detect,
    save: save,
    browser: browser,
    saved: saved,
    queryLang: queryLang
  };
})(typeof window !== "undefined" ? window : this);
