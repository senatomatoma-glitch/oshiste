/* 오시스테 — 장르·지역 키워드 랜딩 페이지 공용 스크립트 (KO/JA 전환)
 * - 기존 페이지와 같은 data-ko / data-ja 쌍을 골라 쓰고, KO 칸엔 일본어, JA 칸엔 한글이 섞이지 않는다.
 * - 첫 언어는 assets/lang-detect.js 의 우선순위(?lang= → 저장된 선택 → 브라우저 언어 → ko)를 따른다.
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
    /* 우선순위: ① ?lang= ② 저장된 선택(localStorage) ③ 브라우저 언어 ④ ko — assets/lang-detect.js */
    if (typeof window !== "undefined" && window.OshisteLang && window.OshisteLang.detect) {
      return window.OshisteLang.detect();
    }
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
      /* data-ko-html / data-ja-html 이 있으면 그 마크업(예: 제목의 nowrap span)을 유지한 채 바꾼다 */
      var html = el.getAttribute(lang === "ja" ? "data-ja-html" : "data-ko-html");
      if (html !== null) {
        el.innerHTML = html;
        return;
      }
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
    document.querySelectorAll("[data-aria-ko][data-aria-ja]").forEach(function (el) {
      el.setAttribute("aria-label", el.getAttribute(lang === "ja" ? "data-aria-ja" : "data-aria-ko"));
    });
    document.querySelectorAll("img[data-alt-ko][data-alt-ja]").forEach(function (el) {
      el.setAttribute("alt", el.getAttribute(lang === "ja" ? "data-alt-ja" : "data-alt-ko"));
    });
    var body = document.body;
    if (body) {
      var title = lang === "ja" ? body.getAttribute("data-title-ja") : body.getAttribute("data-title-ko");
      var desc = lang === "ja" ? body.getAttribute("data-desc-ja") : body.getAttribute("data-desc-ko");
      if (title) {
        document.title = title;
        document.querySelectorAll('meta[property="og:title"], meta[name="twitter:title"]').forEach(function (m) {
          m.setAttribute("content", title);
        });
      }
      if (desc) {
        var md = document.querySelector('meta[name="description"]');
        if (md) md.setAttribute("content", desc);
        document.querySelectorAll('meta[property="og:description"], meta[name="twitter:description"]').forEach(function (m) {
          m.setAttribute("content", desc);
        });
      }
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
