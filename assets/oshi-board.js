/* 推しステ — アーティスト別 推し掲示板 (oshi-board.html)
 * - data/oshi_boards.json: 承認された管理人申請(status=承認)＋公開/固定の投稿だけの静的JSON。
 * - 日本語専用（I18N は日本語のみ）。
 * - ?team=<teamKey> でチーム別掲示板ビュー。未開設チームなら「まだ開設されていません → 最初の管理人に申請する」。
 */
(function () {
  "use strict";

  var DATA_URL = "data/oshi_boards.json";
  var TEAMS_URL = "data/idol_teams.json";
  // フォームリンク正本(代替値) — config タブ meta.forms があればそれを優先する。
  var FORM_DEFAULTS = {
    apps: "https://docs.google.com/forms/d/e/1FAIpQLSebLmzG6QBgtMFdqgtYjORBGbDrnABgf-WG1--ky2aLzxs69w/viewform",
    post: "https://docs.google.com/forms/d/e/1FAIpQLSc7YlDfICmHQ2O7qObfacAKtKFQTlyKZn2HmbyXuWQvvpLK-w/viewform"
  };

  // 人気チームへのすぐ申請リンク（掲示板0件のとき）。
  var POPULAR = [
    { nameJa: "ディノゾール" },
    { nameJa: "みありー" },
    { nameJa: "超★NOVA24’" },
    { nameJa: "宇宙∞プラネクシア" },
    { nameJa: "妖狐繚乱" },
    { nameJa: "キラピュアップ" }
  ];

  var I18N = {

    docTitle: "推しステ · アーティスト別 推し掲示板",
    metaDesc: "推しステのアーティスト別「推し掲示板」— チームごとのファン掲示板を管理人がひらき、応援・レポ・情報・質問を交わす場所。管理人申請もこちら。",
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
  
  };

  var state = {
    lang: "ja",
    data: null,
    forms: {},
    teams: null,
    teamParam: null,
    kind: "all",
    error: false
  };

  function T() { return I18N; }

  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  /* Python board_team_key / team-card.js normName と同じ規則: NFKC 小文字＋文字・数字のみ */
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
    var v = f[kind];
    if (typeof v === "string" && /^https:\/\/docs\.google\.com\/forms\//.test(v)) return v;
    return FORM_DEFAULTS[kind];
  }

  function teamDisplayName(board) {
    if (!board) return "";
    return board.team || board.teamKey || "";
  }

  /* ---------------- language ---------------- */
  function applyLang() {
    document.documentElement.setAttribute("data-lang", "ja");
    document.documentElement.setAttribute("lang", "ja");
    document.title = I18N.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", I18N.metaDesc);
    document.querySelectorAll(".cta-apply").forEach(function (node) {
      node.setAttribute("href", formUrl("apps", "ja"));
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
    var notice = b.noticeJa;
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
      var name = item.nameJa;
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
    if (teamObj) name = teamObj.name || "";
    else if (key) name = key;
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
    var base = board.baseJa || "";
    if (base) badges.appendChild(el("span", "team-badge base", base));
    headMain.appendChild(badges);
    head.appendChild(headMain);
    hero.appendChild(head);

    if (board.intro) hero.appendChild(el("p", "team-intro", board.intro));
    if (board.message) hero.appendChild(el("p", "team-message", "“" + board.message + "”"));
    var notice = board.noticeJa;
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

    // カテゴリフィルターのチップ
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
    fetch(TEAMS_URL, { cache: "force-cache" })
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
      .catch(function () { /* チーム一覧がなくても掲示板は動作する */ });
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
    var team = "";
    try {
      var params = new URLSearchParams(window.location.search);
      team = (params.get("team") || "").trim();
    } catch (err) {
      var m = /[?&]team=([^&#]+)/.exec(window.location.search || "");
      if (m) { try { team = decodeURIComponent(m[1].replace(/\+/g, " ")).trim(); } catch (e2) { team = ""; } }
    }
    state.teamParam = team || null;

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
