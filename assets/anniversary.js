/* 오시스테 — 오시 기념일 캘린더 (anniversary.html)
 * data/idol_anniversaries.json 을 읽어
 *  - 오늘(JST) 기준 다가오는 기념일 TOP 10 (D-DAY / D-N 자동 계산)
 *  - 1월~12월 월간 기념일 캘린더(달력 격자 + 그 달 목록)
 *  - 내 오시 기념일 추가/수정/삭제 (localStorage "anniv:v1" 에만 저장, 서버 전송 0)
 *  - 공동구매(groupbuy.html)로 바로 가는 🎁 생탄제 공동구매 버튼
 * 를 처리한다. 모든 표시 문자열은 STR.ko / STR.ja 로 완전히 분리한다.
 */
(function () {
  "use strict";

  var DATA_URL = "data/idol_anniversaries.json";
  var PERF_URL = "data/anniversary_team_perf.json";
  var LANG_PREF = "pref:lang";
  var LANG_ALT = "oshiste_lang";
  var STORAGE_KEY = "anniv:v1";
  var TOP_N = 10;
  var USER_KINDS = ["birthday", "formation", "oshikatsu", "other"];

  var STR = {
    ko: {
      docTitle: "오시스테 · 오시 기념일 캘린더",
      metaDesc: "공식 확인된 아이돌 팀의 데뷔·결성 기념일과 내 오시 기념일(생일·입덕일)을 D-DAY와 월간 캘린더로 한 화면에서 확인하는 오시스테 기념일 판.",
      ariaLang: "언어 전환",
      todayFmt: function (y, m, d) { return "오늘 " + y + "." + pad2(m) + "." + pad2(d) + " (JST)"; },
      dateFmt: function (m, d) { return m + "월 " + d + "일"; },
      monthTab: function (m) { return m + "월"; },
      monthTitle: function (m, n) { return m + "월 기념일 (" + n + "건)"; },
      monthNoItems: "이 달에는 등록된 기념일이 없어요.",
      monthsAria: "월 선택",
      weekdays: ["일", "월", "화", "수", "목", "금", "토"],
      labelTeam: "팀/이름", labelKind: "종류", labelDate: "날짜 (월/일)", labelMemo: "메모 (선택)",
      phTeam: "예: 내 오시, 팀 이름", phMemo: "예: 생탄제 카페 이벤트",
      monthUnit: "월", dayUnit: "일",
      kDebut: "데뷔", kFormation: "결성", kBirthday: "생일", kOshikatsu: "입덕일", kOther: "기타",
      kinds: { debut: "데뷔", formation: "결성", birthday: "생일", oshikatsu: "입덕일", other: "기타" },
      userKinds: { birthday: "생일", formation: "결성일", oshikatsu: "입덕일", other: "기타" },
      dday: "D-DAY",
      ddayN: function (n) { return "D-" + n; },
      annivCount: function (n) { return n + "주년"; },
      yearFmt: function (y) { return y + "년"; },
      mineTag: "내 기념일",
      source: "출처 ↗",
      sourceAria: "출처 열기",
      addBtn: "➕ 내 오시 기념일 추가",
      closeBtn: "✕ 닫기",
      save: "저장",
      editSave: "수정 저장",
      cancel: "취소",
      edit: "수정",
      del: "삭제",
      gb: "🎁 생탄제 공동구매",
      gbAria: "생탄제 공동구매 페이지로 이동",
      perf: "📅 팀 공연 보기",
      perfAria: "이 팀의 공연 일정 보기",
      errTeam: "팀/이름을 입력해 주세요.",
      errDate: "날짜를 확인해 주세요.",
      confirmDelete: "이 기념일을 삭제할까요?",
      errLoad: "기념일 데이터를 불러오지 못했어요. 인터넷 연결을 확인하고 다시 시도해 줘.",
      emptyUpcoming: "표시할 기념일이 없어요.",
      emptyMine: "아직 추가한 기념일이 없어요. 위의 ➕ 버튼으로 첫 기념일을 추가해 보세요.",
      emptyMonth: "이 달에는 등록된 기념일이 없어요. 내 오시 기념일을 추가해 보세요.",
      more: function (n) { return "+" + n; }
    },
    ja: {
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
      perf: "📅 チームの公演を見る",
      perfAria: "このチームの公演日程を見る",
      errTeam: "チーム・名前を入力してください。",
      errDate: "日付を確認してください。",
      confirmDelete: "この記念日を削除しますか？",
      errLoad: "記念日データを読み込めませんでした。通信状況を確認して、もう一度試してね。",
      emptyUpcoming: "表示できる記念日がありません。",
      emptyMine: "まだ追加した記念日はありません。上の➕ボタンから最初の記念日を追加してみてね。",
      emptyMonth: "この月に登録されている記念日はありません。推し記念日を追加してみてね。",
      more: function (n) { return "+" + n; }
    }
  };

  var state = {
    lang: "ko",
    data: [],
    perf: {},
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
  function tr() { return STR[state.lang] || STR.ko; }

  /* ---------- 날짜(JST) ---------- */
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
  /* 오늘 이후(당일 포함) 가장 가까운 다음 기념일. 2월 29일은 윤년만 계산한다. */
  function nextOccurrence(m, d, today) {
    var todayUTC = Date.UTC(today.y, today.m - 1, today.d);
    for (var y = today.y; y <= today.y + 8; y++) {
      var utc = occurrence(y, m, d);
      if (utc === null) continue;
      if (utc >= todayUTC) return { year: y, days: Math.round((utc - todayUTC) / 86400000) };
    }
    return null;
  }

  /* ---------- 내 기념일 저장(localStorage 전용) ---------- */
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

  /* ---------- 언어 ---------- */
  function readLang() {
    // 우선순위: ① ?lang= ② 저장된 선택 ③ 브라우저 언어 ④ ko — assets/lang-detect.js
    if (typeof window !== "undefined" && window.OshisteLang && window.OshisteLang.detect) {
      return window.OshisteLang.detect();
    }
    try {
      var v = localStorage.getItem(LANG_PREF) || localStorage.getItem(LANG_ALT) || "ko";
      return v === "ja" ? "ja" : "ko";
    } catch (e) { return "ko"; }
  }
  function writeLang(lang) {
    try { localStorage.setItem(LANG_PREF, lang); localStorage.setItem(LANG_ALT, lang); } catch (e) {}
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
    var lang = state.lang;
    var t = tr();
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);
    document.title = t.docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", t.metaDesc);
    var lt = document.getElementById("lang-toggle");
    if (lt) {
      lt.textContent = lang === "ja" ? "KO" : "JA";
      lt.setAttribute("aria-label", t.ariaLang);
    }
    document.querySelectorAll("[data-ko][data-ja]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
    document.querySelectorAll("[data-ko-placeholder][data-ja-placeholder]").forEach(function (el) {
      el.setAttribute("placeholder", el.getAttribute(lang === "ja" ? "data-ja-placeholder" : "data-ko-placeholder"));
    });
    document.querySelectorAll("[data-ko-alt][data-ja-alt]").forEach(function (el) {
      el.setAttribute("alt", el.getAttribute(lang === "ja" ? "data-ja-alt" : "data-ko-alt"));
    });
    var tabs = document.getElementById("month-tabs");
    if (tabs) tabs.setAttribute("aria-label", t.monthsAria);
    buildKindOptions();
    buildDateOptions();
    // 텍스트가 바뀐 뒤 폼이 열려 있으면 버튼 문구도 다시 맞춘다.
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

  /* ---------- 공통 행 모델 ---------- */
  function teamLabel(item) { return state.lang === "ja" ? item.teamJa : item.teamKo; }
  function kindPillCls(kind) {
    if (kind === "debut") return "pill-debut";
    if (kind === "formation") return "pill-formation";
    if (kind === "birthday") return "pill-birthday";
    return "pill-other";
  }
  function kindText(kind) { return tr().kinds[kind] || tr().kinds.other; }
  function titleText(item) {
    if (item.isMine) return tr().userKinds[item.kind] || tr().userKinds.other;
    return state.lang === "ja" ? (item.titleJa || "") : (item.titleKo || "");
  }
  /* 팀 공연 링크 — data/anniversary_team_perf.json 에 있는 팀(다음 공연 목록에 실제 출연)만 연결한다. */
  function perfFor(teamKey) {
    var p = state.perf && teamKey ? state.perf[teamKey] : null;
    return (p && p.search) ? p : null;
  }
  function perfLinkHtml(p, t) {
    if (!p || !p.search) return "";
    var href = "idol-stay.html?team=" + encodeURIComponent(p.search);
    return '<a class="link-perf" href="' + esc(href) + '" aria-label="' + esc(t.perfAria) + '">' + esc(t.perf) + "</a>";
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
        perf: perfFor(a.teamKey), days: nx.days, occYear: nx.year
      });
    });
    state.mine.forEach(function (u) {
      var nx = nextOccurrence(u.month, u.day, today);
      if (!nx) return;
      rows.push({
        isMine: true, id: u.id, team: u.team, kind: u.kind, month: u.month, day: u.day,
        year: null, title: titleText({ isMine: true, kind: u.kind }), memo: u.memo || "",
        sourceUrl: "", perf: null, days: nx.days, occYear: nx.year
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

  /* ---------- 다가오는 기념일 TOP ---------- */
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
      } else {
        var upLinks = [];
        var upPerf = perfLinkHtml(r.perf, t);
        if (upPerf) upLinks.push(upPerf);
        if (/^https?:\/\//i.test(r.sourceUrl || "")) upLinks.push('<a class="link-src" href="' + esc(r.sourceUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(t.sourceAria) + '">' + esc(t.source) + "</a>");
        if (upLinks.length) actions = '<div class="up-actions">' + upLinks.join("") + "</div>";
      }
      return '<li class="' + cls + '" data-kind="' + esc(r.kind) + '" data-mine="' + (r.isMine ? "1" : "0") + '">' +
        '<span class="up-dday ' + dd.cls + '">' + esc(dd.text) + "</span>" +
        '<div class="up-main"><span class="up-team">' + esc(r.team) + "</span>" +
        '<span class="up-meta">' + meta + "</span>" +
        (r.memo ? '<span class="up-meta">' + esc(r.memo) + "</span>" : "") +
        actions + "</div></li>";
    }).join("");
  }

  /* ---------- 월간 캘린더 ---------- */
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
        perf: perfFor(a.teamKey), days: nx ? nx.days : null, occYear: today.y
      });
    });
    state.mine.forEach(function (u) {
      if (u.month !== m) return;
      var nx = nextOccurrence(u.month, u.day, today);
      rows.push({
        isMine: true, id: u.id, team: u.team, kind: u.kind, month: u.month, day: u.day,
        year: null, title: titleText({ isMine: true, kind: u.kind }), memo: u.memo || "",
        sourceUrl: "", perf: null, days: nx ? nx.days : null, occYear: today.y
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
    } else {
      var mlLinks = [];
      var mlPerf = perfLinkHtml(r.perf, t);
      if (mlPerf) mlLinks.push(mlPerf);
      if (/^https?:\/\//i.test(r.sourceUrl || "")) mlLinks.push('<a class="link-src" href="' + esc(r.sourceUrl) + '" target="_blank" rel="noopener noreferrer" aria-label="' + esc(t.sourceAria) + '">' + esc(t.source) + "</a>");
      if (mlLinks.length) actions = '<div class="mine-actions">' + mlLinks.join("") + "</div>";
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

  /* ---------- 내 오시 기념일 목록 ---------- */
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

  /* ---------- 추가/수정/삭제 ---------- */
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
    // 새로 추가한 달을 바로 보여준다(수정이면 보던 달 유지).
    if (!editing) state.month = m;
    renderAll();
  }

  /* ---------- 데이터 로드 ---------- */
  function load() {
    var loading = document.getElementById("loading");
    var errorBox = document.getElementById("load-error");
    if (loading) loading.hidden = false;
    if (errorBox) errorBox.hidden = true;
    var perfFetch = fetch(PERF_URL, { cache: "no-cache" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .catch(function () { return null; });
    return Promise.all([
      fetch(DATA_URL, { cache: "no-cache" })
        .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); }),
      perfFetch
    ])
      .then(function (res) {
        var doc = res[0];
        var perfDoc = res[1];
        state.data = (doc && Array.isArray(doc.anniversaries)) ? doc.anniversaries : [];
        state.perf = (perfDoc && perfDoc.teams && typeof perfDoc.teams === "object") ? perfDoc.teams : {};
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
    var lt = document.getElementById("lang-toggle");
    if (lt) lt.addEventListener("click", function () {
      state.lang = state.lang === "ja" ? "ko" : "ja";
      writeLang(state.lang);
      applyLang();
    });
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
    state.lang = readLang();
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
      state: state, loadMine: loadMine, saveMine: saveMine, renderAll: renderAll,
      perfFor: perfFor, perfLinkHtml: perfLinkHtml
    };
  }
  if (typeof document === "undefined" || !document.getElementById) return;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
