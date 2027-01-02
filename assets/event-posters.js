/* OSHISTE_EVENT_POSTERS — A안: 이벤트 카드 오른쪽 80×106 썸네일 + 탭 확대 모달 (2027-01-02)
 *
 *  - P0 경량화: 메인 JSON(idol_planner_events.json · idol_stay_events_chunk_*.json · idol-stay.html)에는
 *    포스터 데이터를 넣지 않는다. 화면 로드 후 사이드카 data/idol_event_posters.json 을 비동기 1회
 *    (cache: "no-cache") 읽어 data-id 로 카드와 맞춘다.
 *  - 이미지 레포 저장 0: 티켓사 공식 원본 URL 핫링크만, loading="lazy" decoding="async".
 *  - 포스터가 없거나 로드 실패(onerror)면 썸네일 영역만 숨기고 기존 텍스트 카드 레이아웃 100% 유지.
 *  - 탭 → 원본 비율 그대로 확대 모달 + 공연명/일시/장소 + "출처: [티켓사] 공식 포스터" + 티켓 보기 ↗ + 닫기
 *    (바깥 탭 · ✕ · ESC · 닫기 버튼으로 닫힘 · KO/JA 라벨).
 *  - chunk 더보기로 나중에 붙는 카드(MutationObserver)에도 자동 적용.
 */
(function () {
  "use strict";

  var DATA_URL = "data/idol_event_posters.json";
  var POSTERS = null;        // eventId -> { thumb, full, source }
  var loaded = false;
  var observer = null;
  var modalState = { card: null, poster: null, lastFocus: null };

  function docEl() { return document.documentElement; }

  function currentLang() {
    var el = docEl();
    var l = el && el.getAttribute ? el.getAttribute("data-lang") : "ko";
    return l === "ja" ? "ja" : "ko";
  }

  function t(ko, ja) { return currentLang() === "ja" ? ja : ko; }

  function sourceLabel(source) {
    var name = String(source || "").trim();
    if (!name) return "";
    return currentLang() === "ja" ? ("出典：" + name + " 公式ポスター") : ("출처: " + name + " 공식 포스터");
  }

  function artistText(card) {
    var el = card && card.querySelector ? card.querySelector(".artist") : null;
    return el && el.textContent ? String(el.textContent).trim() : "";
  }

  function cardMetaText(card) {
    if (!card || !card.querySelector) return "";
    var parts = [];
    var dateEl = card.querySelector(".date-item .meta-val");
    if (dateEl && dateEl.textContent && String(dateEl.textContent).trim()) parts.push(String(dateEl.textContent).trim());
    var venueEl = card.querySelector(".venue-val");
    if (venueEl && venueEl.textContent && String(venueEl.textContent).trim()) parts.push(String(venueEl.textContent).trim());
    var timeEl = card.querySelector(".date-item .time-chip");
    if (timeEl && timeEl.textContent && String(timeEl.textContent).trim()) parts.push(String(timeEl.textContent).trim());
    return parts.join(" · ");
  }

  function ticketUrlOf(card) {
    if (!card || !card.querySelector) return "";
    var a = card.querySelector("a.ticket-chip") || card.querySelector(".ticket-detail a.info-chip");
    var href = a && a.getAttribute ? String(a.getAttribute("href") || "") : "";
    return /^https?:\/\//i.test(href) ? href : "";
  }

  /* 썸네일 img 로드 실패(onerror) → 썸네일 제거 + 원래 텍스트 카드 레이아웃으로 복원 */
  function revertCard(card, main, col, row) {
    try {
      if (row && row.parentNode) row.parentNode.removeChild(row);
      if (col) {
        var kids = Array.prototype.slice.call(col.childNodes || []);
        kids.forEach(function (c) { main.appendChild(c); });
      }
      if (card) {
        card.removeAttribute("data-poster-applied");
        card.setAttribute("data-poster-failed", "1");
      }
    } catch (err) { /* noop */ }
  }

  /* 카드 1장에 포스터 썸네일 적용. 스텁(아직 청크 안 옴)·포스터 없음·실패 카드는 false. */
  function applyToCard(card) {
    if (!card || !POSTERS) return false;
    var attr = function (k) { return card.getAttribute ? card.getAttribute(k) : null; };
    if (attr("data-poster-applied") === "1") return true;
    if (attr("data-poster-failed") === "1") return false;
    var id = attr("data-id");
    if (!id) return false;
    var poster = POSTERS[id];
    if (!poster || !poster.thumb) return false;
    var main = card.querySelector ? card.querySelector(".ticket-main") : null;
    if (!main) return false;                         // 청크 스텁 — 나중에 다시 시도
    if (main.querySelector && main.querySelector(".poster-row")) {
      card.setAttribute("data-poster-applied", "1");
      return true;
    }
    var kids = Array.prototype.slice.call(main.children || []);
    var moved = kids.filter(function (child) {
      return !(child.classList && child.classList.contains("ticket-row-top"));
    });
    if (!moved.length) return false;

    var row = document.createElement("div");
    row.className = "poster-row";
    var col = document.createElement("div");
    col.className = "poster-col";
    moved.forEach(function (child) { col.appendChild(child); });
    row.appendChild(col);
    main.appendChild(row);

    var artist = artistText(card);
    var btn = document.createElement("button");
    btn.type = "button";
    btn.className = "poster-thumb";
    btn.setAttribute("data-poster-open", id);
    btn.setAttribute("aria-label", t("공식 포스터 크게 보기", "公式ポスターを大きく見る"));
    btn.setAttribute("data-aria-ko", "공식 포스터 크게 보기");
    btn.setAttribute("data-aria-ja", "公式ポスターを大きく見る");

    var img = document.createElement("img");
    img.setAttribute("loading", "lazy");
    img.setAttribute("decoding", "async");
    img.setAttribute("data-poster-thumb", id);
    img.setAttribute("alt", artist + t(" 공식 포스터", " 公式ポスター"));
    img.setAttribute("data-alt-ko", artist + " 공식 포스터");
    img.setAttribute("data-alt-ja", artist + " 公式ポスター");
    img.addEventListener("error", function () { revertCard(card, main, col, row); });

    var tag = document.createElement("span");
    tag.className = "poster-tag";
    tag.setAttribute("data-ko", "공식 포스터");
    tag.setAttribute("data-ja", "公式ポスター");
    tag.textContent = t("공식 포스터", "公式ポスター");

    var zoom = document.createElement("span");
    zoom.className = "poster-zoom";
    zoom.setAttribute("aria-hidden", "true");
    zoom.textContent = "⤢";

    btn.appendChild(img);
    btn.appendChild(tag);
    btn.appendChild(zoom);
    row.appendChild(btn);
    // DOM 에 붙인 뒤 마지막에 src — loading="lazy" 가 확실히 먹는다
    img.src = poster.thumb;
    card.setAttribute("data-poster-applied", "1");
    return true;
  }

  function modalEls() {
    return {
      modal: document.getElementById("poster-modal"),
      img: document.getElementById("poster-modal-img"),
      artist: document.getElementById("poster-modal-artist"),
      meta: document.getElementById("poster-modal-meta"),
      src: document.getElementById("poster-modal-src"),
      ticket: document.getElementById("poster-modal-ticket"),
      closeBtn: document.getElementById("poster-modal-close")
    };
  }

  function renderModal() {
    var els = modalEls();
    if (!els.modal || !modalState.card) return;
    var card = modalState.card;
    var poster = modalState.poster || {};
    var artist = artistText(card);
    var thumb = poster.thumb || "";
    var full = poster.full || thumb;
    if (els.img) {
      els.img.setAttribute("data-thumb", thumb);
      els.img.setAttribute("data-full", full);
      els.img.setAttribute("alt", artist + t(" 공식 포스터", " 公式ポスター"));
      els.img.style.display = "";
      if (els.img.getAttribute("src") !== full) els.img.src = full;
    }
    if (els.artist) els.artist.textContent = artist;
    if (els.meta) els.meta.textContent = cardMetaText(card);
    if (els.src) els.src.textContent = sourceLabel(poster.source || "");
    if (els.ticket) {
      var href = ticketUrlOf(card);
      if (href) {
        els.ticket.setAttribute("href", href);
        els.ticket.hidden = false;
      } else {
        els.ticket.hidden = true;
        els.ticket.removeAttribute("href");
      }
    }
  }

  function openModal(card, poster) {
    var els = modalEls();
    if (!els.modal || !card) return;
    modalState.card = card;
    modalState.poster = poster || {};
    modalState.lastFocus = document.activeElement || null;
    renderModal();
    els.modal.hidden = false;
    els.modal.setAttribute("aria-hidden", "false");
    if (document.body && document.body.classList) document.body.classList.add("poster-modal-open");
    if (els.closeBtn && els.closeBtn.focus) { try { els.closeBtn.focus(); } catch (err) {} }
  }

  function closeModal() {
    var els = modalEls();
    if (!els.modal || els.modal.hidden) return;
    els.modal.hidden = true;
    els.modal.setAttribute("aria-hidden", "true");
    if (document.body && document.body.classList) document.body.classList.remove("poster-modal-open");
    var back = modalState.lastFocus;
    modalState.card = null;
    modalState.poster = null;
    modalState.lastFocus = null;
    if (back && back.focus) { try { back.focus(); } catch (err) {} }
  }

  /* 문서 캡처 단계 클릭 — 썸네일 탭은 카드 펼침(data-toggle)으로 번지지 않게 막고 모달을 연다. */
  function onDocumentClick(e) {
    var target = e && e.target;
    var closest = target && target.closest ? function (sel) { return target.closest(sel); } : function () { return null; };
    var thumb = closest(".poster-thumb");
    if (thumb) {
      if (e.preventDefault) e.preventDefault();
      if (e.stopPropagation) e.stopPropagation();
      var card = closest(".ticket") || (thumb.closest ? thumb.closest(".ticket") : null);
      var id = thumb.getAttribute ? thumb.getAttribute("data-poster-open") : "";
      if (!id && card && card.getAttribute) id = card.getAttribute("data-id");
      if (card && POSTERS && POSTERS[id]) openModal(card, POSTERS[id]);
      return;
    }
    var els = modalEls();
    if (!els.modal || els.modal.hidden) return;
    if (closest("[data-poster-close]") || target === els.modal) {
      if (e.preventDefault) e.preventDefault();
      closeModal();
    }
  }

  function onDocumentKeydown(e) {
    if (e && (e.key === "Escape" || e.key === "Esc" || e.keyCode === 27)) closeModal();
  }

  function applyAll() {
    var list = document.getElementById("list");
    if (!list || !POSTERS || !list.querySelectorAll) return 0;
    var cards = list.querySelectorAll(".ticket[data-id]");
    var n = 0;
    for (var i = 0; i < cards.length; i++) {
      if (applyToCard(cards[i])) n++;
    }
    return n;
  }

  /* chunk 더보기·청크 인플레이트로 새로 붙는 카드에도 자동 적용 */
  function observeList() {
    var list = document.getElementById("list");
    if (!list || observer || typeof MutationObserver !== "function") return;
    observer = new MutationObserver(function (muts) {
      for (var i = 0; i < muts.length; i++) {
        var added = (muts[i] && muts[i].addedNodes) || [];
        for (var j = 0; j < added.length; j++) {
          var node = added[j];
          if (!node || node.nodeType !== 1) continue;
          if (node.classList && node.classList.contains("ticket")) { applyToCard(node); continue; }
          if (node.querySelectorAll) {
            var inner = node.querySelectorAll(".ticket[data-id]");
            for (var k = 0; k < inner.length; k++) applyToCard(inner[k]);
          }
          if (node.closest) {
            var host = node.closest(".ticket[data-id]");
            if (host) applyToCard(host);
          }
        }
      }
    });
    if (observer.observe) observer.observe(list, { childList: true, subtree: true });
  }

  function loadPosters() {
    if (loaded || typeof fetch !== "function") return Promise.resolve(null);
    loaded = true;
    return fetch(DATA_URL, { cache: "no-cache" })
      .then(function (res) {
        if (!res || !res.ok) throw new Error("posters " + (res && res.status));
        return res.json();
      })
      .then(function (doc) {
        var map = (doc && doc.posters) || {};
        POSTERS = map;
        applyAll();
        observeList();
        return doc;
      })
      .catch(function () { loaded = false; return null; });
  }

  function init() {
    document.addEventListener("click", onDocumentClick, true);
    document.addEventListener("keydown", onDocumentKeydown);
    var img = document.getElementById("poster-modal-img");
    if (img && img.addEventListener) {
      img.addEventListener("error", function () {
        var thumb = img.getAttribute("data-thumb") || "";
        var cur = img.getAttribute("src") || "";
        if (thumb && cur !== thumb) { img.src = thumb; return; }
        img.style.display = "none";
      });
    }
    // 언어 전환(KO↔JA) 시 열려 있는 모달의 출처·메타를 지금 언어로 다시 그린다
    try {
      if (typeof MutationObserver === "function" && docEl()) {
        new MutationObserver(function () {
          var els = modalEls();
          if (els.modal && !els.modal.hidden) renderModal();
        }).observe(docEl(), { attributes: true, attributeFilter: ["data-lang"] });
      }
    } catch (err) { /* noop */ }
    // 화면 로드 후 비동기 1회
    if (document.readyState === "complete") loadPosters();
    else if (window.addEventListener) window.addEventListener("load", loadPosters);
  }

  var api = {
    applyAll: applyAll,
    applyToCard: applyToCard,
    open: openModal,
    close: closeModal,
    load: loadPosters,
    _setPosters: function (map) { POSTERS = map || {}; },
    _state: function () { return { posters: POSTERS, loaded: loaded }; }
  };
  if (typeof window !== "undefined") window.OshisteEventPosters = api;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
    else init();
  }
})();
