/* 推しステ — 推し記念日カレンダー (anniversary.html)
 * data/idol_anniversaries.json を読み込んで
 *  - 今日(JST)基準のこれからの記念日 TOP 10（D-DAY / D-N を自動計算）
 *  - 1月〜12月の月間記念日カレンダー（カレンダー格子＋その月の一覧）
 *  - 自分の推し記念日の追加・編集・削除（localStorage "anniv:v1" だけに保存、サーバー送信 0）
 *  - 共同購入(groupbuy.html)へ直接移動する 🎁 生誕祭 共同購入 ボタン
 * を処理する（日本語専用）。
 */
(function () {
  "use strict";

  var DATA_URL = "data/idol_anniversaries.json";
  var STORAGE_KEY = "anniv:v1";
  var TOP_N = 10;
  var USER_KINDS = ["birthday", "formation", "oshikatsu", "other"];

  var STR = {

    docTitle: "推しステ · 推し記念日カレンダー",
    metaDesc: "公式に確認できたアイドルのデビュー・結成記念日と、自分の推し記念日（誕生日・ファンになった日）をD-DAYと月間カレンダーで1画面に確認できる推しステの記念日ページ。",
    ariaLang: "言語切替",
    todayFmt: function (y, m, d) { return "今日 " + y + "." + pad2(m) + "." + pad2(d) + "（JST）"; },
    dateFmt: function (m, d) { return m + "月" + d + "日"; },
    monthTab: function (m) { return m + "月"; },
    monthTitle: function (m, n) { return m + "月の記念日（" + n + "件）"; },
    monthNoItems: "この月に登録されている記念日はありません。",
    monthsAria: "月を選択",
    weekdays: ["日", "月", "火", "水", "木", "金", "土"],
    labelTeam: "チーム・名前", labelKind: "種類", labelDate: "日付（月/日）", labelMemo: "メモ（任意）",
    phTeam: "例：推しの名前、チーム名", phMemo: "例：生誕祭カフェ",
    monthUnit: "月", dayUnit: "日",
    kDebut: "デビュー", kFormation: "結成", kBirthday: "誕生日", kOshikatsu: "ファンになった日", kOther: "その他",
    kinds: { debut: "デビュー", formation: "結成", birthday: "誕生日", oshikatsu: "ファンになった日", other: "その他" },
    userKinds: { birthday: "誕生日", formation: "結成日", oshikatsu: "ファンになった日", other: "その他" },
    dday: "D-DAY",
    ddayN: function (n) { return "D-" + n; },
    annivCount: function (n) { return n + "周年"; },
    yearFmt: function (y) { return y + "年"; },
    mineTag: "自分の記念日",
    source: "出典 ↗",
    sourceAria: "出典を開く",
    addBtn: "➕ 推し記念日を追加",
    closeBtn: "✕ 閉じる",
    save: "保存",
    editSave: "変更を保存",
    cancel: "キャンセル",
    edit: "編集",
    del: "削除",
    gb: "🎁 生誕祭 共同購入",
    gbAria: "生誕祭 共同購入ページへ移動",
    errTeam: "チーム・名前を入力してください。",
    errDate: "日付を確認してください。",
    confirmDelete: "この記念日を削除しますか？",
    errLoad: "記念日データを読み込めませんでした。通信状況を確認して、もう一度試してね。",
    emptyUpcoming: "表示できる記念日がありません。",
    emptyMine: "まだ追加した記念日はありません。上の➕ボタンから最初の記念日を追加してみてね。",
    emptyMonth: "この月に登録されている記念日はありません。推し記念日を追加してみてね。",
    more: function (n) { return "+" + n; }
  
  };

  var state = {
    lang: "ja",
    data: [],
    mine: [],
    month: 1,
    editingId: null,
    loaded: false,
    formOpen: false
  };

  function pad2(n) { return (n < 10 ? "0" : "") + n; }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function tr() { return STR; }

  /* ---------- 日付(JST) ---------- */
  function jstToday() {
    try {
      var parts = new Intl.DateTimeFormat("en-US", {
        timeZone: "Asia/Tokyo", year: "numeric", month: "2-digit", day: "2-digit"
      }).formatToParts(new Date());
      var o = {};
      parts.forEach(function (p) { if (p.type !== "literal") o[p.type] = p.value; });
      return { y: parseInt(o.year, 10), m: parseInt(o.month, 10), d: parseInt(o.day, 10) };
    } catch (e) {
      var t = new Date(Date.now() + 9 * 3600 * 1000);
      return { y: t.getUTCFullYear(), m: t.getUTCMonth() + 1, d: t.getUTCDate() };
    }
  }
  function daysInMonth(y, m) { return new Date(Date.UTC(y, m, 0)).getUTCDate(); }
  function weekdayIndex(y, m, d) { return new Date(Date.UTC(y, m - 1, d)).getUTCDay(); }
  function occurrence(y, m, d) {
    if (m < 1 || m > 12 || d < 1) return null;
    if (d > daysInMonth(y, m)) return null;
    return Date.UTC(y, m - 1, d);
  }
  /* 今日以降（当日含む）でいちばん近い次の記念日。2月29日は閏年のみ計算する。 */
  function nextOccurrence(m, d, today) {
    var todayUTC = Date.UTC(today.y, today.m - 1, today.d);
    for (var y = today.y; y <= today.y + 8; y++) {
      var utc = occurrence(y, m, d);
      if (utc === null) continue;
      if (utc >= todayUTC) return { year: y, days: Math.round((utc - todayUTC) / 86400000) };
    }
    return null;
  }

  /* ---------- 自分の記念日の保存（localStorage 専用） ---------- */
  function normalizeMine(raw) {
    if (!Array.isArray(raw)) return [];
    var out = [];
    raw.forEach(function (it) {
      if (!it || typeof it !== "object") return;
      var m = parseInt(it.month, 10), d = parseInt(it.day, 10);
      var team = String(it.team == null ? "" : it.team).trim();
      if (!team || !(m >= 1 && m <= 12) || !(d >= 1 && d <= 31)) return;
      var kind = USER_KINDS.indexOf(it.kind) >= 0 ? it.kind : "other";
      out.push({
        id: String(it.id || ("u" + Math.random().toString(36).slice(2))),
        team: team,
        kind: kind,
        month: m,
        day: d,
        memo: String(it.memo == null ? "" : it.memo).trim()
      });
    });
    return out;
  }
  function loadMine() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      state.mine = normalizeMine(raw ? JSON.parse(raw) : []);
    } catch (e) { state.mine = []; }
    return state.mine;
  }
  function saveMine() {
    try { localStorage.setItem(STORAGE_KEY, JSON.stringify(state.mine)); } catch (e) {}
  }

  function fillOptions(select, items) {
    if (!select) return;
    var prev = select.value;
    select.innerHTML = items.map(function (it) {
      return '<option value="' + esc(it[0]) + '">' + esc(it[1]) + "</option>";
    }).join("");
    if (prev) select.value = prev;
  }
  function buildKindOptions() {
    var t = tr();
    var sel = document.getElementById("f-kind");
    fillOptions(sel, USER_KINDS.map(function (k) { return [k, t.userKinds[k]]; }));
  }
  function buildDateOptions() {
    var t = tr();
    var ms = document.getElementById("f-month"), ds = document.getElementById("f-day");
    var mo = [], da = [];
    for (var m = 1; m <= 12; m++) mo.push([String(m), m + t.monthUnit]);
    for (var d = 1; d <= 31; d++) da.push([String(d), d + t.dayUnit]);
    fillOptions(ms, mo);
    fillOptions(ds, da);
    if (ms) ms.setAttribute("aria-label", t.labelDate + " " + t.monthUnit);
    if (ds) ds.setAttribute("aria-label", t.labelDate + " " + t.dayUnit);
  }

  function applyLang() {
    document.documentElement.setAttribute("lang", "ja");
    document.documentElement.setAttribute("data-lang", "ja");
    document.title = STR.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", STR.metaDesc);
    var tabs = document.getElementById("month-tabs");
    if (tabs) tabs.setAttribute("aria-label", STR.monthsAria);
    buildKindOptions();
    buildDateOptions();
    syncFormButtons();
    renderAll();
  }
  function syncFormButtons() {
    var t = tr();
    var sub = document.getElementById("f-submit");
    var add = document.getElementById("add-toggle");
    if (sub) sub.textContent = state.editingId ? t.editSave : t.save;
    if (add) add.textContent = state.formOpen ? t.closeBtn : t.addBtn;
  }

  /* ---------- 共通行モデル ---------- */
  function teamLabel(item) { return item.teamJa || ""; }
  function kindPillCls(kind) {
    if (kind === "debut") return "pill-debut";
    if (kind === "formation") return "pill-formation";
    if (kind === "birthday") return "pill-birthday";
    return "pill-other";
  }
  function kindText(kind) { return tr().kinds[kind] || tr().kinds.other; }
  function titleText(item) {
    if (item.isMine) return tr().userKinds[item.kind] || tr().userKinds.other;
    return item.titleJa || "";
  }

  function allItems() {
    var today = jstToday();
    var rows = [];
    state.data.forEach(function (a) {
      var nx = nextOccurrence(a.month, a.day, today);
      if (!nx) return;
      rows.push({
        isMine: false, id: a.id, team: teamLabel(a), kind: a.kind, month: a.month, day: a.day,
        year: a.year, title: titleText(a), memo: "", sourceUrl: a.sourceUrl,
        days: nx.days, occYear: nx.year
      });
    });
    state.mine.forEach(function (u) {
      var nx = nextOccurrence(u.month, u.day, today);
      if (!nx) return;
      rows.push({
        isMine: true, id: u.id, team: u.team, kind: u.kind, month: u.month, day: u.day,
        year: null, title: titleText({ isMine: true, kind: u.kind }), memo: u.memo || "",
        sourceUrl: "", days: nx.days, occYear: nx.year
      });
    });
    rows.sort(function (a, b) {
      if (a.days !== b.days) return a.days - b.days;
      if (a.month !== b.month) return a.month - b.month;
      if (a.day !== b.day) return a.day - b.day;
      return String(a.team).localeCompare(String(b.team));
    });
    return rows;
  }

  function annivCountText(row) {
    if (!row.year) return "";
    var n = row.occYear - row.year;
    if (n < 1) return "";
    return tr().annivCount(n);
  }
  function ddayInfo(days) {
    var t = tr();
    if (days === 0) return { text: t.dday, cls: "today" };
    return { text: t.ddayN(days), cls: days <= 7 ? "soon" : "" };
  }

  /* ---------- これからの記念日 TOP ---------- */
  function renderUpcoming() {
    var box = document.getElementById("upcoming-list");
    var empty = document.getElementById("upcoming-empty");
    if (!box) return;
    var t = tr();
    var today = jstToday();
    var tl = document.getElementById("today-label");
    if (tl) tl.textContent = t.todayFmt(today.y, today.m, today.d);
    var rows = allItems().slice(0, TOP_N);
    if (!rows.length) { box.innerHTML = ""; if (empty) empty.hidden = false; return; }
    if (empty) empty.hidden = true;
    box.innerHTML = rows.map(function (r) {
      var dd = ddayInfo(r.days);
      var cnt = annivCountText(r);
      var cls = "up-item" + (r.days === 0 ? " is-today" : "") + (r.isMine ? " is-mine" : "");
      var meta = '<span class="up-date">' + esc(t.dateFmt(r.month, r.day)) + "</span>" +
        '<span class="pill ' + kindPillCls(r.kind) + '">' + esc(kindText(r.kind)) + "</span>" +
        (cnt ? "<span>" + esc(cnt) + "</span>" : "") +
        (r.isMine ? '<span class="pill pill-mine">' + esc(t.mineTag) + "</span>" : "");
      var actions = "";
      if (r.isMine) {
        if (r.kind === "birthday") {
          actions = '<div class="up-actions"><a class="link-src" href="groupbuy.html" aria-label="' + esc(t.gbAria) + '">' + esc(t.gb) + "</a></div>";
        }
      } else if (/^https?:\/\//i.test(r.sourceUrl || "")) {
        actions = '<div class="up-actions"><a class="link-src" href="' + esc(r.sourceUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(t.sourceAria) + '">' + esc(t.source) + "</a></div>";
      }
      return '<li class="' + cls + '" data-kind="' + esc(r.kind) + '" data-mine="' + (r.isMine ? "1" : "0") + '">' +
        '<span class="up-dday ' + dd.cls + '">' + esc(dd.text) + "</span>" +
        '<div class="up-main"><span class="up-team">' + esc(r.team) + "</span>" +
        '<span class="up-meta">' + meta + "</span>" +
        (r.memo ? '<span class="up-meta">' + esc(r.memo) + "</span>" : "") +
        actions + "</div></li>";
    }).join("");
  }

  /* ---------- 月間カレンダー ---------- */
  function renderMonthTabs() {
    var box = document.getElementById("month-tabs");
    if (!box) return;
    var t = tr();
    var has = {};
    state.data.forEach(function (a) { has[a.month] = true; });
    state.mine.forEach(function (u) { has[u.month] = true; });
    var html = "";
    for (var m = 1; m <= 12; m++) {
      var on = m === state.month;
      html += '<button type="button" role="tab" class="month-tab' + (on ? " active" : "") + (has[m] ? " has-items" : "") +
        '" id="mtab-' + m + '" data-month="' + m + '" aria-selected="' + (on ? "true" : "false") +
        '" aria-controls="month-calendar" tabindex="' + (on ? "0" : "-1") + '">' + esc(t.monthTab(m)) + "</button>";
    }
    box.innerHTML = html;
    box.querySelectorAll(".month-tab").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.month = parseInt(btn.getAttribute("data-month"), 10);
        renderMonthTabs();
        renderCalendar();
        renderMonthList();
      });
    });
  }

  function monthRows(m) {
    var today = jstToday();
    var rows = [];
    state.data.forEach(function (a) {
      if (a.month !== m) return;
      var nx = nextOccurrence(a.month, a.day, today);
      rows.push({
        isMine: false, id: a.id, team: teamLabel(a), kind: a.kind, month: a.month, day: a.day,
        year: a.year, title: titleText(a), memo: "", sourceUrl: a.sourceUrl,
        days: nx ? nx.days : null, occYear: today.y
      });
    });
    state.mine.forEach(function (u) {
      if (u.month !== m) return;
      var nx = nextOccurrence(u.month, u.day, today);
      rows.push({
        isMine: true, id: u.id, team: u.team, kind: u.kind, month: u.month, day: u.day,
        year: null, title: titleText({ isMine: true, kind: u.kind }), memo: u.memo || "",
        sourceUrl: "", days: nx ? nx.days : null, occYear: today.y
      });
    });
    rows.sort(function (a, b) { return a.day - b.day; });
    return rows;
  }

  function renderCalendar() {
    var grid = document.getElementById("month-calendar");
    if (!grid) return;
    var t = tr();
    var today = jstToday();
    var y = today.y;
    var m = state.month;
    var rows = monthRows(m);
    var byDay = {};
    rows.forEach(function (r) { (byDay[r.day] = byDay[r.day] || []).push(r); });

    var html = "";
    t.weekdays.forEach(function (w, i) {
      html += '<div class="cal-wd' + (i === 0 ? " sun" : (i === 6 ? " sat" : "")) + '" role="columnheader">' + esc(w) + "</div>";
    });
    var lead = weekdayIndex(y, m, 1);
    for (var b = 0; b < lead; b++) html += '<div class="cal-cell blank" aria-hidden="true"></div>';
    var total = daysInMonth(y, m);
    for (var d = 1; d <= total; d++) {
      var list = byDay[d] || [];
      var hasData = list.some(function (r) { return !r.isMine; });
      var hasMine = list.some(function (r) { return r.isMine; });
      var isToday = (today.y === y && today.m === m && today.d === d);
      var cls = "cal-cell" + (hasData || hasMine ? " has-anniv" : "") + (hasMine ? " has-mine" : "") + (isToday ? " is-today" : "");
      html += '<div class="' + cls + '" data-day="' + d + '" title="' + esc(t.dateFmt(m, d)) + '">' +
        '<span class="cal-day">' + d + "</span>";
      list.slice(0, 2).forEach(function (r) {
        html += '<span class="cal-ev">' + esc(r.team) + "</span>";
      });
      if (list.length > 2) html += '<span class="cal-more">' + esc(t.more(list.length - 2)) + "</span>";
      html += "</div>";
    }
    grid.innerHTML = html;
  }

  function mlItemHtml(r) {
    var t = tr();
    var cnt = annivCountText(r);
    var meta = '<span class="pill ' + kindPillCls(r.kind) + '">' + esc(kindText(r.kind)) + "</span>" +
      (r.year ? "<span>" + esc(t.yearFmt(r.year)) + "</span>" : "") +
      (cnt ? "<span>" + esc(cnt) + "</span>" : "") +
      (r.isMine ? '<span class="pill pill-mine">' + esc(t.mineTag) + "</span>" : "") +
      (r.days === 0 ? '<span class="pill pill-debut">' + esc(t.dday) + "</span>" : "");
    var actions = "";
    if (r.isMine) {
      actions = '<div class="mine-actions">' +
        '<button type="button" class="btn-mini" data-act="edit" data-id="' + esc(r.id) + '">' + esc(t.edit) + "</button>" +
        '<button type="button" class="btn-mini del" data-act="del" data-id="' + esc(r.id) + '">' + esc(t.del) + "</button>" +
        (r.kind === "birthday" ? '<a class="btn-mini gb" href="groupbuy.html" aria-label="' + esc(t.gbAria) + '">' + esc(t.gb) + "</a>" : "") +
        "</div>";
    } else if (/^https?:\/\//i.test(r.sourceUrl || "")) {
      actions = '<div class="mine-actions"><a class="link-src" href="' + esc(r.sourceUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(t.sourceAria) + '">' + esc(t.source) + "</a></div>";
    }
    return '<li class="ml-item' + (r.isMine ? " is-mine" : "") + '" data-kind="' + esc(r.kind) + '">' +
      '<span class="ml-date">' + esc(pad2(r.month)) + "." + esc(pad2(r.day)) + "</span>" +
      '<div class="ml-body"><span class="ml-team">' + esc(r.team) + "</span>" +
      '<span class="ml-meta">' + meta + "</span>" +
      (r.title ? '<span class="ml-meta">' + esc(r.title) + "</span>" : "") +
      (r.memo ? '<p class="ml-memo">' + esc(r.memo) + "</p>" : "") +
      actions + "</div></li>";
  }

  function bindMineActions(root) {
    if (!root) return;
    root.querySelectorAll("[data-act='edit']").forEach(function (btn) {
      btn.addEventListener("click", function () { startEdit(btn.getAttribute("data-id")); });
    });
    root.querySelectorAll("[data-act='del']").forEach(function (btn) {
      btn.addEventListener("click", function () { deleteMine(btn.getAttribute("data-id")); });
    });
  }

  function renderMonthList() {
    var box = document.getElementById("month-list");
    var empty = document.getElementById("month-empty");
    var head = document.getElementById("month-list-title");
    if (!box) return;
    var t = tr();
    var rows = monthRows(state.month);
    if (head) head.textContent = t.monthTitle(state.month, rows.length);
    if (!rows.length) {
      box.innerHTML = "";
      if (empty) { empty.hidden = false; }
      return;
    }
    if (empty) empty.hidden = true;
    box.innerHTML = rows.map(mlItemHtml).join("");
    bindMineActions(box);
  }

  /* ---------- 自分の推し記念日一覧 ---------- */
  function renderMineList() {
    var box = document.getElementById("mine-list");
    var empty = document.getElementById("mine-empty");
    if (!box) return;
    var t = tr();
    var sorted = state.mine.slice().sort(function (a, b) {
      return (a.month - b.month) || (a.day - b.day);
    });
    if (!sorted.length) {
      box.innerHTML = "";
      if (empty) empty.hidden = false;
      return;
    }
    if (empty) empty.hidden = true;
    box.innerHTML = sorted.map(function (u) {
      var dateTxt = t.dateFmt(u.month, u.day);
      return '<li class="mine-item" data-id="' + esc(u.id) + '" data-kind="' + esc(u.kind) + '">' +
        '<div class="mine-item-head"><span class="mine-team">' + esc(u.team) + "</span>" +
        '<span class="pill ' + kindPillCls(u.kind) + '">' + esc(kindText(u.kind)) + "</span>" +
        '<span class="mine-date">' + esc(dateTxt) + "</span></div>" +
        (u.memo ? '<p class="mine-memo">' + esc(u.memo) + "</p>" : "") +
        '<div class="mine-actions">' +
          '<button type="button" class="btn-mini" data-act="edit" data-id="' + esc(u.id) + '">' + esc(t.edit) + "</button>" +
          '<button type="button" class="btn-mini del" data-act="del" data-id="' + esc(u.id) + '">' + esc(t.del) + "</button>" +
          (u.kind === "birthday" ? '<a class="btn-mini gb" href="groupbuy.html" aria-label="' + esc(t.gbAria) + '">' + esc(t.gb) + "</a>" : "") +
        "</div></li>";
    }).join("");
    bindMineActions(box);
  }

  function renderAll() {
    renderUpcoming();
    renderMonthTabs();
    renderCalendar();
    renderMonthList();
    renderMineList();
  }

  /* ---------- 追加・編集・削除 ---------- */
  function showFormError(msg) {
    var box = document.getElementById("form-error");
    if (!box) return;
    if (!msg) { box.hidden = true; box.textContent = ""; return; }
    box.hidden = false;
    box.textContent = msg;
  }
  function openForm() {
    state.formOpen = true;
    var form = document.getElementById("anniv-form");
    if (form) form.hidden = false;
    var add = document.getElementById("add-toggle");
    if (add) add.setAttribute("aria-expanded", "true");
    syncFormButtons();
  }
  function closeForm() {
    state.formOpen = false;
    state.editingId = null;
    var form = document.getElementById("anniv-form");
    if (form) { form.hidden = true; form.reset(); }
    var add = document.getElementById("add-toggle");
    if (add) add.setAttribute("aria-expanded", "false");
    showFormError("");
    buildKindOptions();
    buildDateOptions();
    syncFormButtons();
  }
  function startEdit(id) {
    var u = state.mine.filter(function (x) { return x.id === id; })[0];
    if (!u) return;
    state.editingId = u.id;
    openForm();
    buildKindOptions();
    buildDateOptions();
    document.getElementById("f-team").value = u.team;
    document.getElementById("f-kind").value = u.kind;
    document.getElementById("f-month").value = String(u.month);
    document.getElementById("f-day").value = String(u.day);
    document.getElementById("f-memo").value = u.memo || "";
    showFormError("");
    syncFormButtons();
    var form = document.getElementById("anniv-form");
    if (form && form.scrollIntoView) {
      try { form.scrollIntoView({ behavior: "smooth", block: "center" }); } catch (e) { form.scrollIntoView(); }
    }
    var team = document.getElementById("f-team");
    if (team) team.focus();
  }
  function deleteMine(id) {
    var t = tr();
    var u = state.mine.filter(function (x) { return x.id === id; })[0];
    if (!u) return;
    var ok = true;
    try { ok = window.confirm(t.confirmDelete); } catch (e) { ok = true; }
    if (!ok) return;
    state.mine = state.mine.filter(function (x) { return x.id !== id; });
    if (state.editingId === id) closeForm();
    saveMine();
    renderAll();
  }
  function submitForm(ev) {
    if (ev && ev.preventDefault) ev.preventDefault();
    var t = tr();
    var team = String(document.getElementById("f-team").value || "").trim();
    var kind = document.getElementById("f-kind").value || "other";
    var m = parseInt(document.getElementById("f-month").value, 10);
    var d = parseInt(document.getElementById("f-day").value, 10);
    var memo = String(document.getElementById("f-memo").value || "").trim();
    if (!team) { showFormError(t.errTeam); return; }
    if (!(m >= 1 && m <= 12) || !(d >= 1 && d <= daysInMonth(2024, m))) { showFormError(t.errDate); return; }
    showFormError("");
    if (state.editingId) {
      state.mine = state.mine.map(function (u) {
        if (u.id !== state.editingId) return u;
        return { id: u.id, team: team, kind: kind, month: m, day: d, memo: memo };
      });
    } else {
      state.mine.push({
        id: "u" + Date.now().toString(36) + Math.floor(Math.random() * 1e6).toString(36),
        team: team, kind: kind, month: m, day: d, memo: memo
      });
    }
    saveMine();
    var editing = !!state.editingId;
    closeForm();
    // 新しく追加した月をすぐ表示する（編集なら見ていた月を維持）。
    if (!editing) state.month = m;
    renderAll();
  }

  /* ---------- データ読み込み ---------- */
  function load() {
    var loading = document.getElementById("loading");
    var errorBox = document.getElementById("load-error");
    if (loading) loading.hidden = false;
    if (errorBox) errorBox.hidden = true;
    return fetch(DATA_URL, { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (doc) {
        state.data = (doc && Array.isArray(doc.anniversaries)) ? doc.anniversaries : [];
        state.loaded = true;
        if (loading) loading.hidden = true;
        renderAll();
      })
      .catch(function () {
        if (loading) loading.hidden = true;
        if (errorBox) errorBox.hidden = false;
        renderAll();
      });
  }

  function bind() {
    var retry = document.getElementById("retry-btn");
    if (retry) retry.addEventListener("click", load);
    var add = document.getElementById("add-toggle");
    if (add) add.addEventListener("click", function () {
      if (state.formOpen) closeForm(); else { state.editingId = null; openForm(); var f = document.getElementById("f-team"); if (f) f.focus(); }
    });
    var cancel = document.getElementById("f-cancel");
    if (cancel) cancel.addEventListener("click", closeForm);
    var form = document.getElementById("anniv-form");
    if (form) form.addEventListener("submit", submitForm);
  }

  function init() {
    var today = jstToday();
    state.lang = "ja";
    state.month = today.m;
    loadMine();
    bind();
    applyLang();
    load();
  }

  if (typeof window !== "undefined") {
    window.AnniversaryCore = {
      STR: STR, esc: esc, jstToday: jstToday, nextOccurrence: nextOccurrence,
      daysInMonth: daysInMonth, normalizeMine: normalizeMine, STORAGE_KEY: STORAGE_KEY,
      state: state, loadMine: loadMine, saveMine: saveMine, renderAll: renderAll
    };
  }
  if (typeof document === "undefined" || !document.getElementById) return;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
