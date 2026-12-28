/* 오시스테 — 상단 🏠 메인 버튼 · 로고 홈 링크의 언어 유지 (2026-12-28)
 *
 * - a.home-btn (우측 상단 🏠) 과 a.hero-home-link (왼쪽 위 로고 + 제목) 의 href 를 현재 화면 언어에 맞춘다.
 *     KO → idol-stay.html
 *     JA → idol-stay.html?lang=ja
 *   ?lang=ja 로 들어오면 assets/lang-detect.js 가 주소에서 lang 파라미터를 지워 버리므로,
 *   링크에 다시 붙여 다음 페이지도 같은 언어로 시작하게 한다.
 * - aria-label 도 data-aria-ko / data-aria-ja 값으로 함께 맞춘다(aria 갱신이 따로 없는 페이지 보완).
 * - 페이지의 KO/JA 토글이 html[data-lang] 을 바꿀 때마다 MutationObserver 로 다시 맞춘다.
 */
(function () {
  "use strict";

  var HOME = "idol-stay.html";
  var SELECTOR = "a.home-btn, a.hero-home-link";

  function currentLang() {
    var root = document.documentElement;
    var lang = (root && (root.getAttribute("data-lang") || root.getAttribute("lang"))) || "ko";
    return lang === "ja" ? "ja" : "ko";
  }

  function homeHref(lang) {
    return lang === "ja" ? HOME + "?lang=ja" : HOME;
  }

  function sync() {
    var lang = currentLang();
    var href = homeHref(lang);
    var nodes = document.querySelectorAll(SELECTOR);
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      if (node.getAttribute("href") !== href) node.setAttribute("href", href);
      var ko = node.getAttribute("data-aria-ko");
      var ja = node.getAttribute("data-aria-ja");
      if (ko && ja) {
        var label = lang === "ja" ? ja : ko;
        if (node.getAttribute("aria-label") !== label) node.setAttribute("aria-label", label);
      }
    }
  }

  function init() {
    sync();
    try {
      if (typeof MutationObserver === "function" && document.documentElement) {
        new MutationObserver(sync).observe(document.documentElement, {
          attributes: true,
          attributeFilter: ["data-lang", "lang"]
        });
      }
    } catch (e) { /* ignore */ }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
