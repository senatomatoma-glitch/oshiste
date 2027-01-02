/* 오시스테(推しステ) — 아티스트별 오시 게시판 (oshi-board.html)
 * - data/oshi_boards.json: 승인된 게시판장 신청(status=승인) + 공개/고정 글만 담긴 정적 JSON.
 * - KO/JA 완전 분리: data-ko/data-ja(정적) + I18N(동적). KO에는 일본어 0, JA에는 한글 0.
 * - ?team=<teamKey> 로 팀별 게시판 뷰. 미개설 팀이면 "아직 개설 전이에요 → 첫 게시판장 신청하기".
 */
(function () {
  "use strict";

  var DATA_URL = "data/oshi_boards.json";
  // 오시 보드용 초경량 팀 인덱스 — name · nameKo · photo 3개 필드만(전체 idol_teams.json 은 1.1MB gz 라 쓰지 않는다).
  var TEAMS_URL = "data/idol_teams_index.json";
  var LANG_KEY = "oshiste_lang";

  // 폼 링크 정본(대체값) — config 탭 meta.forms 가 있으면 그걸 우선한다.
  var FORM_DEFAULTS = {
    apps: {
      ko: "https://docs.google.com/forms/d/e/1FAIpQLScP-kFF7IjZ8KZqOU6BlRBsIFGWy_QN3296yP6UeAGN8NGpPQ/viewform",
      ja: "https://docs.google.com/forms/d/e/1FAIpQLSebLmzG6QBgtMFdqgtYjORBGbDrnABgf-WG1--ky2aLzxs69w/viewform"
    },
    post: {
      ko: "https://docs.google.com/forms/d/e/1FAIpQLSeGNmUIiOQKChtOeoCsw5mb9d-ULgb89RUV8K22sB2f9gPWUw/viewform",
      ja: "https://docs.google.com/forms/d/e/1FAIpQLSc7YlDfICmHQ2O7qObfacAKtKFQTlyKZn2HmbyXuWQvvpLK-w/viewform"
    }
  };

  // 인기 팀 바로 신청 링크 (게시판 0건일 때). nameKo 는 data/idol_teams_index.json 의 nameKo 와 같은 값.
  var POPULAR = [
    { nameJa: "ディノゾール", nameKo: "디노조루" },
    { nameJa: "みありー", nameKo: "미아리" },
    { nameJa: "超★NOVA24’", nameKo: "초★NOVA24’" },
    { nameJa: "宇宙∞プラネクシア", nameKo: "우주∞플라넥시아" },
    { nameJa: "妖狐繚乱", nameKo: "요코료란" },
    { nameJa: "キラピュアップ", nameKo: "키라퓨업" }
  ];

  var I18N = {
    ko: {
      docTitle: "오시스테 · 아티스트별 오시 게시판",
      metaDesc: "오시스테 아티스트별 오시 게시판 — 팀별 팬 게시판을 게시판장이 직접 열고 응원·후기·정보·질문을 나누는 곳. 게시판장 신청도 여기서.",
      langBtn: "JA",
      langAria: "언어 전환",
      loading: "불러오는 중…",
      crownBoard: "👑 게시판장",
      manager: "👑 게시판장",
      notice: "📢 공지",
      postCount: function (n) { return "글 " + n + "건"; },
      pinnedCount: function (n) { return "📌 고정 " + n; },
      openBoard: "게시판 열기 →",
      applyCta: "📋 게시판장 신청",
      kinds: { all: "전체", cheer: "응원", report: "후기", info: "정보", question: "질문", other: "기타" },
      pinnedBadge: "📌 고정",
      writeBtn: "✍️ 글쓰기",
      writeNote: "글은 운영자 확인 뒤 게시판에 표시돼요.",
      postEmpty: "아직 글이 없어요. 첫 글을 남겨 보세요!",
      postEmptyFilter: "이 종류의 글이 아직 없어요.",
      linkLabel: "참고 링크 ↗",
      unopenedTitle: "아직 개설 전이에요",
      unopenedDesc: function (team) {
        return team
          ? "‘" + team + "’ 게시판은 아직 열리지 않았어요. 첫 게시판장이 되어 직접 열어 보세요!"
          : "이 팀 게시판은 아직 열리지 않았어요. 첫 게시판장이 되어 직접 열어 보세요!";
      },
      unopenedHint: "게시판장이 승인되면 이 주소에서 글 목록을 볼 수 있어요.",
      applyFirst: "👑 첫 게시판장 신청하기",
      viewDirectory: "다른 게시판 보기",
      loadError: "게시판 정보를 불러오지 못했어요. 잠시 후 다시 시도해 주세요.",
      retry: "다시 시도",
      kindLabel: "글 종류 필터"
    },
    ja: {
      docTitle: "推しステ · アーティスト別 推し掲示板",
      metaDesc: "推しステのアーティスト別「推し掲示板」— チームごとのファン掲示板を管理人がひらき、応援・レポ・情報・質問を交わす場所。管理人申請もこちら。",
      langBtn: "KO",
      langAria: "言語切替",
      loading: "読み込み中…",
      crownBoard: "👑 管理人",
      manager: "👑 管理人",
      notice: "📢 お知らせ",
      postCount: function (n) { return "投稿 " + n + "件"; },
      pinnedCount: function (n) { return "📌 固定 " + n; },
      openBoard: "掲示板を開く →",
      applyCta: "📋 管理人に申請",
      kinds: { all: "すべて", cheer: "応援", report: "レポ", info: "情報", question: "質問", other: "その他" },
      pinnedBadge: "📌 固定",
      writeBtn: "✍️ 投稿する",
      writeNote: "投稿は運営の確認後に掲示板へ表示されます。",
      postEmpty: "まだ投稿がありません。最初のひとことを書いてみませんか？",
      postEmptyFilter: "この種類の投稿はまだありません。",
      linkLabel: "参考リンク ↗",
      unopenedTitle: "まだ開設されていません",
      unopenedDesc: function (team) {
        return team
          ? "「" + team + "」の掲示板はまだ開いていません。最初の管理人になって開いてみませんか？"
          : "このチームの掲示板はまだ開いていません。最初の管理人になって開いてみませんか？";
      },
      unopenedHint: "管理人が承認されると、このページで投稿の一覧が見られるようになります。",
      applyFirst: "👑 最初の管理人に申請する",
      viewDirectory: "他の掲示板を見る",
      loadError: "掲示板の情報を読み込めませんでした。少し時間をおいて再度お試しください。",
      retry: "もう一度試す",
      kindLabel: "投稿の種類フィルター"
    }
  };

  var state = {
    lang: "ko",
    data: null,
    forms: {},
    teams: null,
    teamParam: null,
    kind: "all",
    error: false
  };

  function T() { return I18N[state.lang] || I18N.ko; }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  /* Python board_team_key / team-card.js normName 과 같은 규칙: NFKC 소문자 + 문자·숫자만 */
  function normName(text) {
    try {
      return String(text || "")
        .normalize("NFKC")
        .toLowerCase()
        .replace(/[^0-9a-z\u3041-\u30ff\u4e00-\u9fff\uac00-\ud7a3]+/g, "");
    } catch (err) {
      return String(text || "").toLowerCase().replace(/\s+/g, "");
    }
  }

  function hasJapanese(text) {
    return /[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f]/.test(String(text || ""));
  }

  function safePhoto(src) {
    var s = String(src || "").trim();
    return /^assets\/teams\/[A-Za-z0-9._\-]+$/.test(s) ? s : "";
  }

  function safeHttpUrl(url) {
    var s = String(url || "").trim();
    if (!/^https?:\/\//i.test(s)) return "";
    try {
      var u = new URL(s);
      return (u.protocol === "http:" || u.protocol === "https:") ? u.href : "";
    } catch (err) { return ""; }
  }

  function managerUrl(board) {
    var m = (board && board.manager) || {};
    var links = m.links || {};
    var u = safeHttpUrl(m.platform === "instagram" ? links.instagram : links.x);
    if (!u) u = safeHttpUrl(links.x) || safeHttpUrl(links.instagram);
    return u;
  }

  function formUrl(kind, lang) {
    var f = state.forms || {};
    var key = kind === "apps" ? (lang === "ja" ? "apps" : "appsKo") : (lang === "ja" ? "post" : "postKo");
    var v = f[key];
    if (typeof v === "string" && /^https:\/\/docs\.google\.com\/forms\//.test(v)) return v;
    return FORM_DEFAULTS[kind][lang === "ja" ? "ja" : "ko"];
  }

  function teamDisplayName(board) {
    if (!board) return "";
    if (state.lang === "ja") return board.team || board.teamKey;
    var mapTeam = state.teams ? state.teams.get(normName(board.team)) : null;
    if (board.teamKo) return board.teamKo;
    if (mapTeam && mapTeam.nameKo) return mapTeam.nameKo;
    if (board.team && !hasJapanese(board.team)) return board.team;
    return board.teamKey || "팀";
  }

  /* ---------------- language ---------------- */
  function applyLang() {
    var lang = state.lang;
    var tr = T();
    document.documentElement.setAttribute("data-lang", lang);
    document.documentElement.setAttribute("lang", lang);
    document.title = tr.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", tr.metaDesc);
    var btn = document.getElementById("lang-toggle");
    if (btn) {
      btn.textContent = tr.langBtn;
      btn.setAttribute("aria-label", tr.langAria);
    }
    document.querySelectorAll("[data-ko]").forEach(function (node) {
      var v = node.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
      if (v !== null) node.textContent = v;
    });
    document.querySelectorAll("[data-ko-href]").forEach(function (node) {
      var v = node.getAttribute(lang === "ja" ? "data-ja-href" : "data-ko-href");
      if (v) node.setAttribute("href", v);
    });
    document.querySelectorAll(".cta-apply").forEach(function (node) {
      node.setAttribute("href", formUrl("apps", lang));
    });
    render();
  }

  /* ---------------- render: directory ---------------- */
  function updateStats() {
    var boards = (state.data && state.data.boards) || [];
    var posts = (state.data && state.data.posts) || [];
    var b = document.getElementById("stat-boards");
    var p = document.getElementById("stat-posts");
    if (b) b.textContent = String(boards.length);
    if (p) p.textContent = String(posts.length);
  }

  function renderDirectory() {
    var tr = T();
    var boards = (state.data && state.data.boards) || [];
    updateStats();
    var list = document.getElementById("board-list");
    var empty = document.getElementById("directory-empty");
    list.innerHTML = "";
    if (!boards.length) {
      list.hidden = true;
      empty.hidden = false;
      renderPopular();
      return;
    }
    empty.hidden = true;
    list.hidden = false;
    boards.forEach(function (b) { list.appendChild(boardCard(b)); });
  }

  function boardCard(b) {
    var tr = T();
    var lang = state.lang;
    var card = el("article", "board-card");
    var photo = safePhoto(b.photo);
    if (photo) {
      var img = document.createElement("img");
      img.className = "bc-thumb";
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.src = photo;
      img.addEventListener("error", function () {
        if (img.parentNode) img.replaceWith(el("div", "bc-thumb-fallback", "👑"));
      });
      card.appendChild(img);
    } else {
      card.appendChild(el("div", "bc-thumb-fallback", "👑"));
    }
    var main = el("div", "bc-main");
    var top = el("div", "bc-top");
    top.appendChild(el("span", "bc-crown", tr.crownBoard));
    top.appendChild(el("h3", "bc-team", teamDisplayName(b)));
    main.appendChild(top);

    var m = b.manager || {};
    var mgr = el("p", "bc-manager");
    mgr.appendChild(document.createTextNode(tr.manager + " "));
    var mu = managerUrl(b);
    if (mu) {
      var a = document.createElement("a");
      a.href = mu;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.textContent = m.handle || "";
      mgr.appendChild(a);
    } else if (m.handle) {
      mgr.appendChild(document.createTextNode(m.handle));
    }
    if (m.nickname) mgr.appendChild(el("span", "bc-nick", " · " + m.nickname));
    main.appendChild(mgr);

    if (b.intro) main.appendChild(el("p", "bc-intro", b.intro));
    var notice = lang === "ja" ? b.noticeJa : b.noticeKo;
    if (notice) main.appendChild(el("p", "bc-notice", tr.notice + ": " + notice));

    var foot = el("div", "bc-foot");
    var meta = tr.postCount(b.postCount || 0);
    if (b.pinnedCount) meta += " · " + tr.pinnedCount(b.pinnedCount);
    foot.appendChild(el("span", "bc-meta", meta));
    var open = el("a", "bc-open", tr.openBoard);
    open.href = "oshi-board.html?team=" + encodeURIComponent(b.teamKey || "");
    foot.appendChild(open);
    main.appendChild(foot);
    card.appendChild(main);
    return card;
  }

  function renderPopular() {
    var host = document.getElementById("popular-list");
    if (!host) return;
    host.innerHTML = "";
    var tr = T();
    var lang = state.lang;
    POPULAR.forEach(function (item) {
      var key = normName(item.nameJa);
      var teamObj = state.teams ? state.teams.get(key) : null;
      var name = lang === "ja" ? item.nameJa : ((teamObj && teamObj.nameKo) || item.nameKo);
      var row = el("div", "pop-item");
      var teamLink = el("a", "pop-team", name);
      teamLink.href = "oshi-board.html?team=" + encodeURIComponent(key);
      row.appendChild(teamLink);
      var apply = el("a", "pop-apply", tr.applyCta);
      apply.href = formUrl("apps", lang);
      apply.target = "_blank";
      apply.rel = "noopener";
      row.appendChild(apply);
      host.appendChild(row);
    });
  }

  /* ---------------- render: team view ---------------- */
  function findBoard(key) {
    var boards = (state.data && state.data.boards) || [];
    for (var i = 0; i < boards.length; i++) {
      var b = boards[i];
      if (b.teamKey === key) return b;
      if (normName(b.teamKey) && normName(b.teamKey) === normName(key)) return b;
    }
    return null;
  }

  function renderTeam() {
    var host = document.getElementById("team-content");
    host.innerHTML = "";
    var key = state.teamParam;
    var board = findBoard(key);
    if (!board) {
      renderUnopened(host, key);
      return;
    }
    renderBoard(host, board);
  }

  function renderUnopened(host, key) {
    var tr = T();
    var lang = state.lang;
    var teamObj = state.teams ? state.teams.get(key) : null;
    if (!teamObj) teamObj = state.teams ? state.teams.get(normName(key)) : null;
    var name = "";
    if (teamObj) {
      if (lang === "ja") name = teamObj.name || "";
      else name = teamObj.nameKo || (hasJapanese(teamObj.name) ? "" : (teamObj.name || ""));
    } else if (key && !(lang === "ko" && hasJapanese(key))) {
      name = key;
    }
    var card = el("section", "empty-card");
    card.appendChild(el("div", "empty-crown", "👑"));
    card.appendChild(el("h2", "unopened-title", tr.unopenedTitle));
    card.appendChild(el("p", null, tr.unopenedDesc(name)));
    card.appendChild(el("p", "unopened-hint", tr.unopenedHint));
    var apply = el("a", "cta-btn primary", tr.applyFirst);
    apply.href = formUrl("apps", lang);
    apply.target = "_blank";
    apply.rel = "noopener";
    card.appendChild(apply);
    var back = el("a", "cta-btn secondary", tr.viewDirectory);
    back.href = "oshi-board.html";
    card.appendChild(back);
    host.appendChild(card);
  }

  function renderBoard(host, board) {
    var tr = T();
    var lang = state.lang;
    var hero = el("section", "team-hero");
    var head = el("div", "team-head");
    var photo = safePhoto(board.photo);
    if (!photo && state.teams) {
      var mapTeam = state.teams.get(normName(board.team));
      if (mapTeam) photo = safePhoto(mapTeam.photo);
    }
    if (photo) {
      var img = document.createElement("img");
      img.className = "bc-thumb";
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.src = photo;
      img.addEventListener("error", function () {
        if (img.parentNode) img.replaceWith(el("div", "bc-thumb-fallback", "👑"));
      });
      head.appendChild(img);
    } else {
      head.appendChild(el("div", "bc-thumb-fallback", "👑"));
    }
    var headMain = el("div", "bc-main");
    headMain.appendChild(el("h2", "team-title", teamDisplayName(board)));
    var badges = el("div", "team-badges");
    var m = board.manager || {};
    var mgrBadge = el("span", "team-badge manager", tr.manager + " " + (m.handle || ""));
    var mu = managerUrl(board);
    if (mu) {
      var ma = el("a", "team-badge manager", tr.manager + " " + (m.handle || ""));
      ma.href = mu;
      ma.target = "_blank";
      ma.rel = "noopener noreferrer";
      badges.appendChild(ma);
    } else {
      badges.appendChild(mgrBadge);
    }
    if (m.nickname) badges.appendChild(el("span", "team-badge nick", m.nickname));
    var base = lang === "ja" ? (board.baseJa || "") : (board.baseKo || "");
    if (base) badges.appendChild(el("span", "team-badge base", base));
    headMain.appendChild(badges);
    head.appendChild(headMain);
    hero.appendChild(head);

    if (board.intro) hero.appendChild(el("p", "team-intro", board.intro));
    if (board.message) hero.appendChild(el("p", "team-message", "“" + board.message + "”"));
    var notice = lang === "ja" ? board.noticeJa : board.noticeKo;
    if (notice) hero.appendChild(el("p", "team-notice", tr.notice + ": " + notice));

    var actions = el("div", "team-actions");
    var write = el("a", "cta-btn primary write-btn", tr.writeBtn);
    write.href = formUrl("post", lang);
    write.target = "_blank";
    write.rel = "noopener";
    actions.appendChild(write);
    hero.appendChild(actions);
    hero.appendChild(el("p", "cta-note", tr.writeNote));
    host.appendChild(hero);

    var allPosts = ((state.data && state.data.posts) || []).filter(function (p) {
      return p.teamKey === board.teamKey;
    });

    // 카테고리 필터 칩
    var counts = { all: allPosts.length };
    allPosts.forEach(function (p) {
      var k = p.kind || "other";
      counts[k] = (counts[k] || 0) + 1;
    });
    var kindKeys = ["all", "cheer", "report", "info", "question"];
    if (counts.other) kindKeys.push("other");
    if (state.kind !== "all" && kindKeys.indexOf(state.kind) < 0) state.kind = "all";
    var chips = el("div", "kind-chips");
    chips.setAttribute("role", "group");
    chips.setAttribute("aria-label", tr.kindLabel);
    kindKeys.forEach(function (k) {
      var b = el("button", "kind-chip", tr.kinds[k] + " (" + (counts[k] || 0) + ")");
      b.type = "button";
      b.setAttribute("data-kind", k);
      b.setAttribute("aria-pressed", state.kind === k ? "true" : "false");
      b.addEventListener("click", function () {
        state.kind = k;
        renderTeam();
      });
      chips.appendChild(b);
    });
    host.appendChild(chips);

    var posts = allPosts.filter(function (p) {
      return state.kind === "all" || (p.kind || "other") === state.kind;
    });
    if (!posts.length) {
      host.appendChild(el("div", "post-empty", state.kind === "all" ? tr.postEmpty : tr.postEmptyFilter));
      return;
    }
    var list = el("div", "post-list");
    posts.forEach(function (p) { list.appendChild(postCard(p)); });
    host.appendChild(list);
  }

  function postCard(p) {
    var tr = T();
    var card = el("article", "post-card" + (p.pinned ? " pinned" : ""));
    var top = el("div", "post-top");
    if (p.pinned) top.appendChild(el("span", "post-badge pin", tr.pinnedBadge));
    var kind = p.kind || "other";
    top.appendChild(el("span", "post-badge " + kind, tr.kinds[kind] || tr.kinds.other));
    card.appendChild(top);
    card.appendChild(el("h3", "post-title", p.title || ""));
    var meta = [p.author || "", p.createdAt || ""].filter(Boolean).join(" · ");
    if (meta) card.appendChild(el("p", "post-meta", meta));
    card.appendChild(el("p", "post-body", p.body || ""));
    var u = safeHttpUrl(p.url);
    if (u) {
      var a = el("a", "post-link", tr.linkLabel);
      a.href = u;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      card.appendChild(a);
    }
    return card;
  }

  function renderTeamError() {
    var host = document.getElementById("team-content");
    host.innerHTML = "";
    var tr = T();
    var box = el("div", "load-error");
    box.appendChild(el("p", null, tr.loadError));
    var btn = el("button", "retry-btn", tr.retry);
    btn.type = "button";
    btn.addEventListener("click", loadAndRender);
    box.appendChild(btn);
    host.appendChild(box);
  }

  function render() {
    var tr = T();
    if (state.data) updateStats();
    if (state.teamParam) {
      document.getElementById("directory-view").hidden = true;
      document.getElementById("team-view").hidden = false;
      if (state.data) {
        renderTeam();
      } else if (state.error) {
        renderTeamError();
      } else {
        var host = document.getElementById("team-content");
        host.innerHTML = "";
        host.appendChild(el("div", "loading", tr.loading));
      }
      return;
    }
    document.getElementById("team-view").hidden = true;
    document.getElementById("directory-view").hidden = false;
    var loading = document.getElementById("directory-loading");
    var err = document.getElementById("directory-error");
    var list = document.getElementById("board-list");
    var empty = document.getElementById("directory-empty");
    if (state.data) {
      loading.hidden = true;
      err.hidden = true;
      renderDirectory();
    } else {
      loading.hidden = !!(state.error);
      err.hidden = !state.error;
      list.hidden = true;
      empty.hidden = true;
      var retryText = document.querySelector("#directory-retry");
      if (retryText) retryText.textContent = tr.retry;
    }
  }

  /* ---------------- data ---------------- */
  function loadTeams() {
    if (!window.fetch) return;
    fetch(TEAMS_URL, { cache: "no-cache" })
      .then(function (res) { if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?")); return res.json(); })
      .then(function (doc) {
        var map = new Map();
        var teams = (doc && doc.teams) || [];
        for (var i = 0; i < teams.length; i++) {
          var team = teams[i];
          if (!team || !team.name) continue;
          var key = normName(team.name);
          if (key && !map.has(key)) map.set(key, team);
        }
        state.teams = map;
        render();
      })
      .catch(function () { /* 팀 목록 없이도 게시판은 동작 */ });
  }

  function loadAndRender() {
    state.error = false;
    render();
    fetch(DATA_URL, { cache: "no-store" })
      .then(function (res) { if (!res || !res.ok) throw new Error("HTTP " + (res ? res.status : "?")); return res.json(); })
      .then(function (doc) {
        state.data = doc || { boards: [], posts: [], meta: {} };
        state.forms = (doc && doc.meta && doc.meta.forms) || {};
        render();
      })
      .catch(function () {
        state.error = true;
        render();
      });
  }

  function init() {
    state.lang = (typeof window !== "undefined" && window.OshisteLang && window.OshisteLang.detect)
      ? window.OshisteLang.detect() : (function () {
        try {
          var saved = localStorage.getItem(LANG_KEY) || localStorage.getItem("pref:lang");
          if (saved === "ja" || saved === "ko") return saved;
        } catch (err) { /* ignore */ }
        return "ko";
      })();

    var team = "";
    try {
      var params = new URLSearchParams(window.location.search);
      team = (params.get("team") || "").trim();
    } catch (err) {
      var m = /[?&]team=([^&#]+)/.exec(window.location.search || "");
      if (m) { try { team = decodeURIComponent(m[1].replace(/\+/g, " ")).trim(); } catch (e2) { team = ""; } }
    }
    state.teamParam = team || null;

    var toggle = document.getElementById("lang-toggle");
    if (toggle) {
      toggle.addEventListener("click", function () {
        state.lang = state.lang === "ko" ? "ja" : "ko";
        try {
          localStorage.setItem(LANG_KEY, state.lang);
          localStorage.setItem("pref:lang", state.lang);
          localStorage.setItem("oshiste_lang", state.lang);
        } catch (err) { /* ignore */ }
        applyLang();
      });
    }
    var retry = document.getElementById("directory-retry");
    if (retry) retry.addEventListener("click", loadAndRender);

    applyLang();
    loadTeams();
    loadAndRender();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
