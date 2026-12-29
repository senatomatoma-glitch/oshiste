/* 오시스테 — 상단 탭 바 "더보기" 토글 (모바일 3×2 그리드, 2026-12-29)
 *
 * 모바일(≤899.98px): 핵심 5탭 + [더보기 ▾] 버튼이 3×2 그리드로 보이고,
 *                    버튼을 누르면 나머지 탭(.hero-meta-more)이 아래에 펼쳐진다.
 *                    (현재 페이지가 나머지 탭 중 하나면 HTML 에 data-more-open="true" 로 열려 있다)
 * 데스크톱(≥900px): CSS 가 버튼을 숨기고 .hero-meta-more 를 display:contents 로 펼쳐 둔다.
 * 언어(KO/JA)는 문서의 data-lang 을 따라 버튼 문구를 다시 맞춘다.
 */
(function (global) {
  "use strict";

  var MORE_KO = "더보기 ▾", MORE_JA = "もっと見る ▾";
  var LESS_KO = "접기 ▴", LESS_JA = "閉じる ▴";

  function currentLang() {
    var de = global.document && global.document.documentElement;
    var lang = (de && (de.getAttribute("data-lang") || de.getAttribute("lang"))) || "ko";
    return lang === "ja" ? "ja" : "ko";
  }

  function labels(btn, open) {
    var ko = btn.getAttribute(open ? "data-ko-less" : "data-ko-more") || (open ? LESS_KO : MORE_KO);
    var ja = btn.getAttribute(open ? "data-ja-less" : "data-ja-more") || (open ? LESS_JA : MORE_JA);
    return { ko: ko, ja: ja };
  }

  function sync(btn) {
    var open = btn.getAttribute("aria-expanded") === "true";
    var l = labels(btn, open);
    // data-ko / data-ja 는 각 페이지의 언어 적용 스크립트(landing.js 등)가 다시 읽는다.
    btn.setAttribute("data-ko", l.ko);
    btn.setAttribute("data-ja", l.ja);
    btn.textContent = currentLang() === "ja" ? l.ja : l.ko;
  }

  function boxFor(btn) {
    if (!btn.closest) return null;
    return btn.closest("[data-more-open]") || btn.closest(".hero-meta, .nav");
  }

  function setOpen(btn, open) {
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    var box = boxFor(btn);
    if (box) box.setAttribute("data-more-open", open ? "true" : "false");
    sync(btn);
  }

  function init() {
    var btns = global.document ? global.document.querySelectorAll(".hero-more-btn") : [];
    for (var i = 0; i < btns.length; i++) {
      (function (btn) {
        if (!btn.__heroMoreBound) {
          btn.__heroMoreBound = true;
          btn.addEventListener("click", function () {
            setOpen(btn, btn.getAttribute("aria-expanded") !== "true");
          });
        }
        sync(btn);
      })(btns[i]);
    }
  }

  function boot() {
    init();
    // 언어 전환(data-lang 변경) 뒤 버튼 문구를 현재 펼침 상태에 맞춘다.
    if (typeof MutationObserver !== "undefined" && global.document) {
      new MutationObserver(function () { init(); })
        .observe(global.document.documentElement, { attributes: true, attributeFilter: ["data-lang", "lang"] });
    }
  }

  if (global.document) {
    if (global.document.readyState === "loading") {
      global.document.addEventListener("DOMContentLoaded", boot);
    } else {
      boot();
    }
  }
})(typeof window !== "undefined" ? window : this);
