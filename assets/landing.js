/* 오시스테 — 장르·지역 키워드 랜딩 페이지 공용 스크립트 (KO/JA 전환)
 * - 기존 페이지와 같은 data-ko / data-ja 쌍을 골라 쓰고, KO 칸엔 일본어, JA 칸엔 한글이 섞이지 않는다.
 * - 언어 설정은 localStorage(pref:lang · oshiste_lang)에 저장한다. ?lang=ja 로 바로 일본어 모드도 가능하다.
 * - 서버로 보내는 값은 없다.
 */
(function () {
  "use strict";

  var LANG_PREF = "pref:lang";
  var LANG_ALT = "oshiste_lang";
  var state = { lang: "ko" };

  function queryParam(name) {
    try {
      if (typeof window === "undefined" || !window.location || typeof window.location.search !== "string") return "";
      var raw = window.location.search.replace(/^\?/, "");
      if (!raw) return "";
      var parts = raw.split("&");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split("=");
        if (decodeURIComponent(kv[0] || "") === name) return decodeURIComponent((kv[1] || "").replace(/\+/g, " "));
      }
    } catch (e) {}
    return "";
  }

  function readLang() {
    var q = queryParam("lang");
    if (q === "ja" || q === "ko") return q;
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

  function applyLang() {
    var lang = state.lang;
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);
    document.querySelectorAll("[data-ko][data-ja]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
    var body = document.body;
    if (body) {
      var title = lang === "ja" ? body.getAttribute("data-title-ja") : body.getAttribute("data-title-ko");
      if (title) document.title = title;
      var desc = lang === "ja" ? body.getAttribute("data-desc-ja") : body.getAttribute("data-desc-ko");
      var md = document.querySelector('meta[name="description"]');
      if (md && desc) md.setAttribute("content", desc);
    }
    var lt = document.getElementById("lang-toggle");
    if (lt) lt.textContent = lang === "ja" ? "KO" : "JA";
  }

  function init() {
    state.lang = readLang();
    applyLang();
    var lt = document.getElementById("lang-toggle");
    if (lt) {
      lt.addEventListener("click", function () {
        state.lang = state.lang === "ja" ? "ko" : "ja";
        writeLang(state.lang);
        applyLang();
      });
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
