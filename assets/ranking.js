/* 오시스테 — 멤버·그룹 X 팔로워 랭킹 (ranking.html)
 * data/idol_member_followers.json 하나를 읽어 멤버 랭킹 · 그룹 합계 랭킹을 그린다.
 * - 언어 전환은 landing.js(data-ko/data-ja)와 같은 저장값(pref:lang)을 쓰고,
 *   동적으로 그리는 목록·placeholder·aria 는 이 파일이 언어에 맞춰 다시 그린다.
 * - HTML 은 esc() 로 이스케이프한다(외부 데이터는 텍스트로만 쓴다).
 * - 서버로 보내는 값은 없다. GA4(OshisteGA4.event)만 탭·검색·그룹 필터 이벤트를 보낸다.
 */
(function () {
  "use strict";

  var DATA_URL = "data/idol_member_followers.json";
  var LANG_PREF = "pref:lang";
  var LANG_ALT = "oshiste_lang";

  var STR = {
    ko: {
      docTitle: "오시스테 · 🏆 멤버·그룹 X 팔로워 랭킹",
      metaDesc: "오시스테에 수록된 아이돌 멤버와 그룹의 X 팔로워 수를 멤버별·그룹 합계별로 순위를 매겨 보여 주는 랭킹 페이지. 멤버 사진·이름·그룹·개인 X 링크와 집계 시점을 함께 확인하고, 그룹 필터와 검색으로 원하는 멤버를 찾아보세요.",
      ariaLang: "언어 전환",
      searchPh: "멤버 이름·핸들·그룹 검색",
      searchAria: "멤버 검색",
      filterAria: "그룹 필터",
      tabAria: "랭킹 구분",
      allTeams: "전체 그룹",
      result: function (shown, total) { return "전체 " + total + "명 중 " + shown + "명 표시"; },
      resultTeams: function (n) { return "그룹 " + n + "팀"; },
      partial: function (c, t) { return "일부 집계 " + c + "/" + t + "명"; },
      full: function (c, t) { return "전체 집계 " + c + "/" + t + "명"; },
      counted: function (c, t) { return "멤버 " + t + "명 중 " + c + "명 집계"; },
      officialX: "𝕏 공식 X",
      officialFollowers: function (txt) { return "공식 X 팔로워 " + txt; },
      noOfficialFollowers: "공식 X 팔로워 —",
      followersAria: function (n) { return n + " 팔로워"; },
      noMembers: "검색 조건에 맞는 멤버가 없어요.",
      noTeams: "아직 집계된 그룹이 없어요.",
      asof: function (d) { return "집계 시점: " + d + " · X 팔로워 수는 수집 시점 기준"; },
      teamLinkAria: function (team) { return team + " 공연·숙소 보기"; },
      handleAria: function (name) { return name + " X 프로필"; },
      loading: "랭킹을 불러오는 중…",
      error: "랭킹 데이터를 불러오지 못했어. 인터넷 연결을 확인하고 다시 시도해 줘.",
      suffix: "만"
    },
    ja: {
      docTitle: "推しステ · 🏆 メンバー・グループ フォロワーランキング",
      metaDesc: "推しステに収録されたアイドルメンバーとグループのXフォロワー数を、メンバー別・グループ合計別にランキングで表示。メンバー写真・名前・グループ・個人Xリンクと集計時点を一緒に確認でき、グループ絞り込みや検索で探せます。",
      ariaLang: "言語切替",
      searchPh: "メンバー名・ID・グループで検索",
      searchAria: "メンバー検索",
      filterAria: "グループ絞り込み",
      tabAria: "ランキング切替",
      allTeams: "すべてのグループ",
      result: function (shown, total) { return "全" + total + "人中 " + shown + "人表示"; },
      resultTeams: function (n) { return "グループ" + n + "組"; },
      partial: function (c, t) { return "一部集計 " + c + "/" + t + "人"; },
      full: function (c, t) { return "全体集計 " + c + "/" + t + "人"; },
      counted: function (c, t) { return "メンバー" + t + "人中" + c + "人集計"; },
      officialX: "𝕏 公式",
      officialFollowers: function (txt) { return "公式Xフォロワー " + txt; },
      noOfficialFollowers: "公式Xフォロワー —",
      followersAria: function (n) { return n + " フォロワー"; },
      noMembers: "検索条件に合うメンバーがいません。",
      noTeams: "まだ集計されたグループがいません。",
      asof: function (d) { return "集計時点: " + d + "・Xフォロワー数は収集時点基準"; },
      teamLinkAria: function (team) { return team + " の公演・宿を見る"; },
      handleAria: function (name) { return name + " のXプロフィール"; },
      loading: "ランキングを読み込み中…",
      error: "ランキングデータを読み込めなかったよ。通信状況を確認して、もう一度試してね。",
      suffix: "万"
    }
  };

  var state = { lang: "ko", tab: "members", data: null, search: "", team: "all", loaded: false, failed: false, searchTimer: null };

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function tr() { return STR[state.lang] || STR.ko; }
  function byId(id) { return document.getElementById(id); }
  function show(el) { if (el) el.hidden = false; }
  function hide(el) { if (el) el.hidden = true; }

  function currentLang() {
    var dl = document.documentElement.getAttribute("data-lang");
    if (dl === "ja" || dl === "ko") return dl;
    if (typeof window !== "undefined" && window.OshisteLang && window.OshisteLang.detect) {
      try { return window.OshisteLang.detect() === "ja" ? "ja" : "ko"; } catch (e) { /* ignore */ }
    }
    return "ko";
  }
  function writeLang(lang) {
    try {
      localStorage.setItem(LANG_PREF, lang);
      localStorage.setItem(LANG_ALT, lang);
    } catch (e) { /* ignore */ }
  }
  function queryParam(name) {
    try {
      var raw = (window.location.search || "").replace(/^\?/, "");
      if (!raw) return "";
      var parts = raw.split("&");
      for (var i = 0; i < parts.length; i++) {
        var kv = parts[i].split("=");
        if (decodeURIComponent(kv[0] || "") === name) return decodeURIComponent((kv[1] || "").replace(/\+/g, " "));
      }
    } catch (e) { /* ignore */ }
    return "";
  }

  /* ---------- 숫자 표기: 12.3万 / 12.3만 / 123,456 ---------- */
  function exactNumber(n) {
    var v = Number(n);
    if (!isFinite(v)) return "—";
    return v.toLocaleString("en-US");
  }
  function compactNumber(n, lang) {
    var v = Number(n);
    if (!isFinite(v)) return "—";
    if (v < 10000) return exactNumber(v);
    var man = v / 10000;
    var text;
    if (man >= 100) text = Math.round(man).toLocaleString("en-US");
    else text = man.toFixed(1).replace(/\.0$/, "");
    return text + (lang === "ja" ? "万" : "만");
  }

  /* ---------- 언어 ---------- */
  function applyStaticCopy() {
    var lang = state.lang;
    var T = tr();
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);
    document.querySelectorAll("[data-ko][data-ja]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
    document.querySelectorAll("img[data-alt-ko][data-alt-ja]").forEach(function (el) {
      el.setAttribute("alt", el.getAttribute(lang === "ja" ? "data-alt-ja" : "data-alt-ko"));
    });
    document.querySelectorAll("[data-aria-ko][data-aria-ja]").forEach(function (el) {
      el.setAttribute("aria-label", el.getAttribute(lang === "ja" ? "data-aria-ja" : "data-aria-ko"));
    });
    document.title = T.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", T.metaDesc);
    document.querySelectorAll('meta[property="og:title"], meta[name="twitter:title"]').forEach(function (m) { m.setAttribute("content", T.docTitle); });
    document.querySelectorAll('meta[property="og:description"], meta[name="twitter:description"]').forEach(function (m) { m.setAttribute("content", T.metaDesc); });

    var lt = byId("lang-toggle");
    if (lt) {
      lt.textContent = lang === "ja" ? "KO" : "JA";
      lt.setAttribute("aria-label", T.ariaLang);
    }
    var search = byId("rk-search");
    if (search) {
      search.setAttribute("placeholder", T.searchPh);
      search.setAttribute("aria-label", T.searchAria);
    }
    var sel = byId("rk-team-filter");
    if (sel) sel.setAttribute("aria-label", T.filterAria);
    var tabs = byId("rk-panel-members") && byId("rk-panel-members").parentNode.querySelector(".rk-tabs");
    if (tabs) tabs.setAttribute("aria-label", T.tabAria);
    var loading = byId("loading");
    if (loading) loading.textContent = T.loading;
    var errP = byId("load-error") && byId("load-error").querySelector("p");
    if (errP) errP.textContent = T.error;
    var errBtn = byId("retry-btn");
    if (errBtn) errBtn.textContent = lang === "ja" ? "もう一度試す" : "다시 시도";
    var emptyM = byId("rk-member-empty");
    if (emptyM) emptyM.textContent = T.noMembers;
    var emptyT = byId("rk-team-empty");
    if (emptyT) emptyT.textContent = T.noTeams;
  }

  function updateDynamicCopy() {
    var T = tr();
    var doc = state.data;
    if (!doc) return;
    var asof = byId("rk-asof");
    if (asof) asof.textContent = T.asof(doc.checkedAt || "—");
    var resM = byId("rk-member-result");
    if (resM) {
      var total = (doc.members || []).length;
      resM.textContent = T.result(filteredMembers().length, total);
    }
    var resT = byId("rk-team-result");
    if (resT) resT.textContent = T.resultTeams((doc.teams || []).length);
  }

  /* ---------- 데이터 ---------- */
  function filteredMembers() {
    var doc = state.data;
    if (!doc) return [];
    var list = doc.members || [];
    var team = state.team;
    var terms = state.search.toLowerCase().split(/\s+/).filter(Boolean);
    return list.filter(function (m) {
      if (team !== "all" && m.teamKey !== team) return false;
      if (!terms.length) return true;
      var hay = [m.name, m.nameKo, m.handle, "@" + m.handle, m.team].join(" ").toLowerCase();
      for (var i = 0; i < terms.length; i++) {
        if (hay.indexOf(terms[i]) < 0) return false;
      }
      return true;
    });
  }

  function displayName(m) {
    if (state.lang === "ja") return m.name || m.nameKo || "";
    return m.nameKo || m.name || "";
  }

  function avatarHtml(photo, fallbackText, name, cls) {
    var c = "rank-ava" + (cls ? " " + cls : "");
    var initial = String(fallbackText || name || "?").trim().charAt(0) || "?";
    if (photo) {
      return '<span class="' + c + '"><img src="' + esc(photo) + '" alt="' + esc(name) + '" loading="lazy" decoding="async" width="46" height="46"></span>';
    }
    return '<span class="' + c + '"><span class="rank-ava-fallback" aria-hidden="true">' + esc(initial) + '</span></span>';
  }

  function rankNoHtml(rank) {
    var cls = "rank-no";
    if (rank === 1) cls += " top1";
    else if (rank === 2) cls += " top2";
    else if (rank === 3) cls += " top3";
    return '<span class="' + cls + '" aria-hidden="true">' + esc(rank) + "</span>";
  }

  function figureHtml(followers, label) {
    return '<div class="rank-figure" title="' + esc(exactNumber(followers)) + '" aria-label="' + esc(label) + '">' +
      '<span class="rank-count">' + esc(compactNumber(followers, state.lang)) + "</span>" +
      '<span class="rank-exact">' + esc(exactNumber(followers)) + "</span></div>";
  }

  function memberRowHtml(m) {
    var T = tr();
    var name = displayName(m);
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(m.team || "");
    var handleUrl = /^https?:/i.test(m.xUrl || "") ? m.xUrl : (m.handle ? "https://x.com/" + m.handle : "");
    var handleHtml = "";
    if (m.handle && handleUrl) {
      handleHtml = '<a class="rank-handle" href="' + esc(handleUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' +
        esc(T.handleAria(name)) + '">@' + esc(m.handle) + "</a>";
    }
    return '<li class="rank-row member-row" data-rank="' + esc(m.rank) + '" data-team-key="' + esc(m.teamKey || "") + '">' +
      rankNoHtml(Number(m.rank)) +
      avatarHtml(m.photo, name, name) +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<span class="rank-name">' + esc(name) + "</span>" +
          (m.team ? '<a class="rank-team" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(m.team)) + '">' + esc(m.team) + "</a>" : "") +
        "</div>" +
        '<div class="rank-meta">' + handleHtml + "</div>" +
      "</div>" +
      figureHtml(m.followers, T.followersAria(exactNumber(m.followers))) +
      "</li>";
  }

  function teamRowHtml(t) {
    var T = tr();
    var teamHref = "idol-stay.html?team=" + encodeURIComponent(t.name || "");
    var counted = Number(t.countedMembers) || 0;
    var total = Number(t.memberCount) || counted;
    var badge = t.partial ? '<span class="rank-badge partial">' + esc(T.partial(counted, total)) + "</span>"
      : '<span class="rank-badge full">' + esc(T.full(counted, total)) + "</span>";
    var officialLink = "";
    if (t.officialX && /^https?:/i.test(t.officialX)) {
      officialLink = '<a class="rank-handle" href="' + esc(t.officialX) + '" target="_blank" rel="noopener noreferrer" aria-label="' +
        esc((t.name || "") + " " + T.officialX) + '">' + esc(T.officialX) + "</a>";
    }
    var officialFollowers;
    if (t.officialXFollowers !== null && t.officialXFollowers !== undefined && isFinite(Number(t.officialXFollowers))) {
      officialFollowers = '<span class="rank-meta-item">' + esc(T.officialFollowers(compactNumber(t.officialXFollowers, state.lang) + " (" + exactNumber(t.officialXFollowers) + ")")) + "</span>";
    } else {
      officialFollowers = '<span class="rank-meta-item">' + esc(T.noOfficialFollowers) + "</span>";
    }
    return '<li class="rank-row team-row" data-rank="' + esc(t.rank) + '" data-team-key="' + esc(t.teamKey || "") + '">' +
      rankNoHtml(Number(t.rank)) +
      avatarHtml(t.photo, t.name, t.name, "team-ava") +
      '<div class="rank-body">' +
        '<div class="rank-line">' +
          '<a class="rank-name rank-name-link" href="' + esc(teamHref) + '" aria-label="' + esc(T.teamLinkAria(t.name)) + '">' + esc(t.name) + "</a>" +
          badge +
        "</div>" +
        '<div class="rank-meta">' +
          '<span class="rank-meta-item">' + esc(T.counted(counted, total)) + "</span>" +
          officialLink + officialFollowers +
        "</div>" +
      "</div>" +
      figureHtml(t.followersSum, T.followersAria(exactNumber(t.followersSum))) +
      "</li>";
  }

  function rebuildTeamSelect() {
    var sel = byId("rk-team-filter");
    if (!sel) return;
    var T = tr();
    var doc = state.data;
    var teams = (doc && doc.teams) || [];
    var html = '<option value="all">' + esc(T.allTeams) + "</option>";
    teams.forEach(function (t) {
      html += '<option value="' + esc(t.teamKey || "") + '">' + esc(t.name || "") + "</option>";
    });
    sel.innerHTML = html;
    var exists = state.team === "all" || teams.some(function (t) { return t.teamKey === state.team; });
    sel.value = exists ? state.team : "all";
    state.team = sel.value;
  }

  function renderMembers() {
    var T = tr();
    var list = byId("rk-member-list");
    var empty = byId("rk-member-empty");
    var res = byId("rk-member-result");
    if (!list) return;
    if (!state.data) { list.innerHTML = ""; return; }
    var rows = filteredMembers();
    list.innerHTML = rows.map(memberRowHtml).join("");
    if (empty) empty.hidden = rows.length > 0;
    if (res) res.textContent = T.result(rows.length, (state.data.members || []).length);
  }

  function renderTeams() {
    var T = tr();
    var list = byId("rk-team-list");
    var empty = byId("rk-team-empty");
    var res = byId("rk-team-result");
    if (!list) return;
    if (!state.data) { list.innerHTML = ""; return; }
    var teams = state.data.teams || [];
    list.innerHTML = teams.map(teamRowHtml).join("");
    if (empty) empty.hidden = teams.length > 0;
    if (res) res.textContent = T.resultTeams(teams.length);
  }

  function renderStats() {
    var doc = state.data;
    if (!doc) return;
    var checked = byId("rk-checked-at");
    if (checked) checked.textContent = doc.checkedAt || "—";
    var counts = doc.counts || {};
    var totalTeams = (doc.teams || []).length;
    var partial = counts.partialTeams;
    if (partial === undefined || partial === null) {
      partial = (doc.teams || []).filter(function (t) { return t.partial; }).length;
    }
    var mc = byId("rk-member-count");
    if (mc) mc.textContent = String(counts.members !== undefined ? counts.members : (doc.members || []).length);
    var tc = byId("rk-team-count");
    if (tc) tc.textContent = String(counts.teams !== undefined ? counts.teams : totalTeams);
    var pc = byId("rk-partial-count");
    if (pc) pc.textContent = String(partial);
    var banner = byId("ranking-sample-banner");
    if (banner) banner.hidden = !doc.isSample;
  }

  function renderAll() {
    renderStats();
    rebuildTeamSelect();
    renderMembers();
    renderTeams();
    updateDynamicCopy();
  }

  /* ---------- 탭 ---------- */
  function switchTab(tab, silent) {
    state.tab = tab === "teams" ? "teams" : "members";
    var buttons = document.querySelectorAll("[data-rk-tab]");
    buttons.forEach(function (btn) {
      var on = btn.getAttribute("data-rk-tab") === state.tab;
      btn.classList.toggle("active", on);
      btn.setAttribute("aria-selected", on ? "true" : "false");
      btn.setAttribute("tabindex", on ? "0" : "-1");
    });
    var pm = byId("rk-panel-members");
    var pt = byId("rk-panel-teams");
    if (pm) pm.hidden = state.tab !== "members";
    if (pt) pt.hidden = state.tab !== "teams";
    if (!silent && window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
      window.OshisteGA4.event("filter_use", { filter_type: "ranking_tab", filter_value: state.tab });
    }
    if (!silent) updateDynamicCopy();
  }

  /* ---------- 데이터 로드 ---------- */
  function load() {
    var loading = byId("loading");
    var errorBox = byId("load-error");
    state.failed = false;
    show(loading);
    hide(errorBox);
    fetch(DATA_URL, { cache: "no-store" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (doc) {
        if (!doc || !Array.isArray(doc.members) || !Array.isArray(doc.teams)) throw new Error("bad schema");
        state.data = doc;
        state.loaded = true;
        hide(loading);
        renderAll();
      })
      .catch(function () {
        state.failed = true;
        hide(loading);
        show(errorBox);
      });
  }

  function syncLang() {
    state.lang = currentLang();
    applyStaticCopy();
    if (state.data) {
      rebuildTeamSelect();
      renderMembers();
      renderTeams();
      updateDynamicCopy();
    }
  }

  function init() {
    state.lang = currentLang();

    var initialTab = queryParam("tab");
    if (initialTab !== "teams" && initialTab !== "members") {
      initialTab = (window.location.hash || "").replace(/^#/, "");
    }
    if (initialTab === "teams") state.tab = "teams";

    var tabs = document.querySelectorAll("[data-rk-tab]");
    tabs.forEach(function (btn) {
      btn.addEventListener("click", function () {
        switchTab(btn.getAttribute("data-rk-tab"));
      });
    });
    switchTab(state.tab, true);

    var search = byId("rk-search");
    if (search) {
      search.addEventListener("input", function () {
        state.search = String(search.value || "").trim();
        renderMembers();
        updateDynamicCopy();
        if (state.searchTimer) window.clearTimeout(state.searchTimer);
        state.searchTimer = window.setTimeout(function () {
          state.searchTimer = null;
          var v = String(search.value || "").replace(/\s+/g, " ").trim();
          if (!v) return;
          if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
            window.OshisteGA4.event("search_use", { search_term: v.slice(0, 50), search_length: v.length });
          }
        }, 600);
      });
    }

    var sel = byId("rk-team-filter");
    if (sel) {
      sel.addEventListener("change", function () {
        state.team = sel.value || "all";
        renderMembers();
        updateDynamicCopy();
        if (window.OshisteGA4 && typeof window.OshisteGA4.event === "function") {
          window.OshisteGA4.event("filter_use", { filter_type: "ranking_team", filter_value: state.team });
        }
      });
    }

    var retry = byId("retry-btn");
    if (retry) retry.addEventListener("click", load);

    var lt = byId("lang-toggle");
    if (lt) {
      // landing.js 가 먼저 언어를 바꾼 뒤(같은 클릭) 그 값을 읽어 동적 목록을 다시 그린다.
      lt.addEventListener("click", function () {
        window.setTimeout(syncLang, 0);
      });
    }

    syncLang();
    load();
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();

  // 테스트·디버그용 (브라우저 밖에서는 쓰지 않는다)
  if (typeof window !== "undefined") {
    window.RankingCore = {
      STR: STR,
      compactNumber: compactNumber,
      exactNumber: exactNumber,
      switchTab: switchTab
    };
  }
})();
