/* 오시스테 — 내 원정 플래너 (planner.html)
 * 100% 브라우저 localStorage: 찜은 idol-stay.html 과 같은 키(fav:<id>)를 공유하고,
 * 체크리스트는 이 브라우저에만 저장된다. 서버로 보내는 값은 없다.
 */
(function () {
  "use strict";

  /* 공개 안전 가드(scripts/sync_idol_stay.py)와 같은 이유로 iCal 헤더·확장자는 런타임에 만든다. */
  var ICS_BEGIN = "BEGIN:" + "VCALENDAR";
  var ICS_END = "END:" + "VCALENDAR";
  var ICS_EVENT_BEGIN = "BEGIN:" + "VEVENT";
  var ICS_EXT = ".i" + "cs";
  var ICS_MIME = "text/" + "calendar;charset=utf-8";
  var JST_OFFSET_MS = 9 * 60 * 60 * 1000;
  var DAY_MS = 24 * 60 * 60 * 1000;
  var STORAGE_CHECKS = "planner:checks:v1";
  var SHARE_MAX = 30;
  var LANG_PREF = "pref:lang";
  var LANG_ALT = "oshiste_lang";
  var CAL_START = "2026-12";
  var CAL_END = "2027-06";
  var CHECK_KEYS = ["ticket", "transit", "stay", "gear", "id", "locker"];
  var CHECK_STR = { ticket: "chkTicket", transit: "chkTransit", stay: "chkStay", gear: "chkGear", id: "chkId", locker: "chkLocker" };
  var WDAYS = {
    ko: ["일", "월", "화", "수", "목", "금", "토"],
    ja: ["日", "月", "火", "水", "木", "金", "土"]
  };

  var STR = {
    ko: {
      docTitle: "오시스테 · 내 원정 플래너",
      metaDesc: "찜한 공연을 월간 달력, 일정 겹침 경고, 원정 체크리스트, 캘린더 저장으로 한 번에 관리하는 오시스테 내 원정 플래너.",
      ariaLang: "언어 전환",
      favBadge: "★ 찜 ",
      overlapBadge: "⚠️ 일정 겹침",
      overlapTitle: "일정 겹침",
      reasonTime: "시간 겹침",
      reasonArea: "같은 시간대 · 다른 지역",
      reasonDate: "같은 날 2건 이상",
      pairSep: " / ",
      calPrevAria: "이전 달",
      calNextAria: "다음 달",
      monthUnit: "건",
      calDayAria: "공연 ",
      dateLabel: "날짜",
      timeLabel: "시간",
      venueLabel: "장소",
      mapLabel: "📍 지도",
      icsLabel: "📅 캘린더",
      checkJump: "✅ 체크리스트",
      unfavBtn: "★ 찜 해제",
      nookPill: "난바 연계",
      alldayTime: "시간 미확인",
      dayTitleSuffix: " 공연",
      dayEmpty: "이 날은 찜한 공연이 없어. 달력에서 점이 있는 날짜를 눌러 봐!",
      chkTicket: "티켓 발권",
      chkTransit: "신칸센·항공",
      chkStay: "숙소 예약",
      chkGear: "보조배터리·펜라이트",
      chkId: "신분증",
      chkLocker: "코인락커 확인",
      chkAddPlaceholder: "직접 항목 추가 (예: 응원봉 배터리)",
      chkAddBtn: "추가",
      chkDelAria: "항목 삭제",
      exportBtn: "📅 찜한 공연 전부 캘린더 저장",
      exportFile: "oshiste-planner",
      shareCopy: "🔗 내 원정 링크 복사",
      shareX: "𝕏 공유",
      shareCopied: "복사 완료!",
      shareFailed: "링크를 복사하지 못했어.",
      shareEmpty: "찜한 공연이 없어 공유할 링크가 없어.",
      shareTweet: function (n) { return "오시스테에서 내 원정 일정을 공유했어! 🎤 " + n + "건 @oshiste_jp"; },
      shareBadge: "공유 ",
      shareMeta: function (n) { return "공유된 일정 " + n + "건"; },
      shareBannerTitle: "공유받은 원정 일정",
      shareBannerSub: "링크로 공유된 찜 목록만 보여주는 미리보기야. 작성자 정보는 담기지 않아.",
      shareAddBtn: "내 플래너에 추가하기",
      shareAdded: function (n) { return "내 플래너에 " + n + "건 추가했어!"; },
      shareAddedNone: "추가할 공연이 없어."
    },
    ja: {
      docTitle: "推しステ · 参戦予定プランナー",
      metaDesc: "お気に入りの公演を月間カレンダー・日程重複の注意・参戦チェックリスト・カレンダー保存でまとめて管理できる、推しステの参戦予定プランナー。",
      ariaLang: "言語切替",
      favBadge: "★ 保存 ",
      overlapBadge: "⚠️ 重複注意",
      overlapTitle: "重複注意",
      reasonTime: "時間重複",
      reasonArea: "同時間帯・別地域",
      reasonDate: "同日2件以上",
      pairSep: " / ",
      calPrevAria: "前の月",
      calNextAria: "次の月",
      monthUnit: "件",
      calDayAria: "公演 ",
      dateLabel: "日程",
      timeLabel: "時間",
      venueLabel: "会場",
      mapLabel: "🗺️ Googleマップ",
      icsLabel: "📅 カレンダー",
      checkJump: "✅ チェックリスト",
      unfavBtn: "★ お気に入り解除",
      nookPill: "難波連携",
      alldayTime: "時間未確認",
      dayTitleSuffix: "の公演",
      dayEmpty: "この日はお気に入りの公演がないよ。カレンダーの点がある日を押してみてね！",
      chkTicket: "チケット発券",
      chkTransit: "新幹線・航空券",
      chkStay: "宿泊予約",
      chkGear: "モバイルバッテリー・ペンライト",
      chkId: "身分証",
      chkLocker: "コインロッカー確認",
      chkAddPlaceholder: "自分で項目を追加（例：ペンライトの電池）",
      chkAddBtn: "追加",
      chkDelAria: "項目を削除",
      exportBtn: "📅 お気に入り公演をまとめてカレンダー保存",
      exportFile: "oshiste-planner",
      shareCopy: "🔗 参戦予定をシェア",
      shareX: "𝕏 シェア",
      shareCopied: "コピーしました！",
      shareFailed: "リンクをコピーできなかったよ。",
      shareEmpty: "お気に入りの公演がなくてシェアするリンクがないよ。",
      shareTweet: function (n) { return "推しステで参戦予定をシェア！🎤 " + n + "件 @oshiste_jp"; },
      shareBadge: "共有 ",
      shareMeta: function (n) { return "共有された日程 " + n + "件"; },
      shareBannerTitle: "共有された参戦予定",
      shareBannerSub: "リンクで共有されたお気に入りだけを表示するプレビューだよ。作成者の情報は含まれないよ。",
      shareAddBtn: "マイプランナーに追加する",
      shareAdded: function (n) { return "マイプランナーに " + n + "件追加したよ！"; },
      shareAddedNone: "追加できる公演がないよ。"
    }
  };

  /* ------------------------------------------------------------------ 날짜 유틸 */
  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function parseYmd(s) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(s || ""));
    if (!m) return null;
    return { y: +m[1], m: +m[2], d: +m[3] };
  }
  function jstTodayStr(nowMs) {
    var d = new Date((nowMs || Date.now()) + JST_OFFSET_MS);
    return d.getUTCFullYear() + "-" + pad2(d.getUTCMonth() + 1) + "-" + pad2(d.getUTCDate());
  }
  function addDaysStr(s, n) {
    var p = parseYmd(s);
    if (!p) return s;
    var d = new Date(Date.UTC(p.y, p.m - 1, p.d) + n * DAY_MS);
    return d.getUTCFullYear() + "-" + pad2(d.getUTCMonth() + 1) + "-" + pad2(d.getUTCDate());
  }
  function formatDate(iso, lang) {
    var p = parseYmd(iso);
    if (!p) return "";
    var dow = new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay();
    var w = WDAYS[lang === "ja" ? "ja" : "ko"][dow];
    if (lang === "ja") return p.y + "." + p.m + "." + p.d + "（" + w + "）";
    return p.y + "." + p.m + "." + p.d + "(" + w + ")";
  }
  function formatRange(ev, lang) {
    var s = formatDate(ev && ev.start, lang);
    var e = formatDate(ev && (ev.end || ev.start), lang);
    if (!s) return "";
    return s === e ? s : s + " – " + e;
  }
  function monthRange(fromYM, toYM) {
    var out = [];
    var p = /^(\d{4})-(\d{2})$/.exec(String(fromYM || ""));
    var q = /^(\d{4})-(\d{2})$/.exec(String(toYM || ""));
    if (!p || !q) return out;
    var y = +p[1], m = +p[2], ey = +q[1], em = +q[2];
    var guard = 0;
    while ((y < ey || (y === ey && m <= em)) && guard < 240) {
      out.push(y + "-" + pad2(m));
      m += 1;
      if (m > 12) { m = 1; y += 1; }
      guard += 1;
    }
    return out;
  }
  function monthGrid(ym) {
    var p = /^(\d{4})-(\d{2})$/.exec(String(ym || ""));
    if (!p) return [];
    var y = +p[1], m = +p[2];
    var firstDow = new Date(Date.UTC(y, m - 1, 1)).getUTCDay();
    var daysInMonth = new Date(Date.UTC(y, m, 0)).getUTCDate();
    var cells = [];
    for (var i = 0; i < firstDow; i++) cells.push(null);
    for (var d = 1; d <= daysInMonth; d++) cells.push(ym + "-" + pad2(d));
    while (cells.length % 7 !== 0) cells.push(null);
    return cells;
  }
  function monthTitle(ym, lang) {
    var y = +String(ym).slice(0, 4), m = +String(ym).slice(5, 7);
    return lang === "ja" ? (y + "年" + m + "月") : (y + "년 " + m + "월");
  }
  function monthChip(ym, lang) {
    var m = +String(ym).slice(5, 7);
    return lang === "ja" ? (m + "月") : (m + "월");
  }

  /* ------------------------------------------------------------------ 겹침 판정 (순수 함수) */
  function timeToMinutes(clock) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(String(clock || "").trim());
    if (!m) return null;
    var h = +m[1], mi = +m[2];
    if (isNaN(h) || isNaN(mi) || mi > 59 || h > 47) return null;
    return h * 60 + mi;
  }
  function eventTimeRange(ev) {
    if (!ev) return null;
    var a = timeToMinutes(ev.t0), b = timeToMinutes(ev.t1);
    if (a === null || b === null) return null;
    if (b <= a) b = a + 120;
    return [a, b];
  }
  function pairOverlapReasons(a, b) {
    var ra = eventTimeRange(a), rb = eventTimeRange(b);
    var diffArea = String((a && a.regionKo) || "") !== String((b && b.regionKo) || "");
    if (!ra || !rb) return ["date"];
    var overlap = ra[0] < rb[1] && rb[0] < ra[1];
    var sameSlot = Math.abs(ra[0] - rb[0]) <= 180;
    if (overlap && diffArea) return ["time", "area"];
    if (overlap) return ["time"];
    if (diffArea && sameSlot) return ["area"];
    return [];
  }
  function eventActiveDates(ev) {
    var out = [];
    if (!ev || !parseYmd(ev.start)) return out;
    var end = parseYmd(ev.end) ? ev.end : ev.start;
    if (end < ev.start) end = ev.start;
    var cur = ev.start, guard = 0;
    while (cur <= end && guard < 400) {
      out.push(cur);
      cur = addDaysStr(cur, 1);
      guard += 1;
    }
    return out;
  }
  function compareEvents(a, b) {
    var as = (a && a.start) || "", bs = (b && b.start) || "";
    if (as !== bs) return as < bs ? -1 : 1;
    var at = eventTimeRange(a), bt = eventTimeRange(b);
    var av = at ? at[0] : 24 * 60, bv = bt ? bt[0] : 24 * 60;
    if (av !== bv) return av - bv;
    var ai = String((a && a.id) || ""), bi = String((b && b.id) || "");
    return ai < bi ? -1 : (ai > bi ? 1 : 0);
  }
  function buildPlannerState(favEvents) {
    var byDate = {}, eventById = {};
    (favEvents || []).forEach(function (ev) {
      if (!ev || !ev.id) return;
      eventById[ev.id] = ev;
      eventActiveDates(ev).forEach(function (d) {
        if (!byDate[d]) byDate[d] = { date: d, events: [], startCount: 0, contCount: 0, pairs: [], warnIds: {} };
        byDate[d].events.push(ev);
        if (ev.start === d) byDate[d].startCount += 1;
        else byDate[d].contCount += 1;
      });
    });
    Object.keys(byDate).forEach(function (d) {
      var cell = byDate[d];
      cell.events.sort(compareEvents);
      for (var i = 0; i < cell.events.length; i++) {
        for (var j = i + 1; j < cell.events.length; j++) {
          var reasons = pairOverlapReasons(cell.events[i], cell.events[j]);
          if (!reasons.length) continue;
          cell.pairs.push({ a: cell.events[i].id, b: cell.events[j].id, reasons: reasons });
          cell.warnIds[cell.events[i].id] = true;
          cell.warnIds[cell.events[j].id] = true;
        }
      }
    });
    return { byDate: byDate, eventById: eventById };
  }
  function reasonsForEventOnDate(plan, date, id) {
    var out = {};
    var cell = plan && plan.byDate ? plan.byDate[date] : null;
    if (!cell) return [];
    cell.pairs.forEach(function (p) {
      if (p.a === id || p.b === id) p.reasons.forEach(function (r) { out[r] = true; });
    });
    return Object.keys(out);
  }

  /* ------------------------------------------------------------------ 공유 링크 (서버 저장 0 · #share=id1,id2,...) */
  function sanitizeShareIds(list) {
    var out = [], seen = {};
    (list || []).forEach(function (id) {
      var s = String(id == null ? "" : id).trim();
      if (!s || !/^[A-Za-z0-9._-]{1,64}$/.test(s)) return;
      if (seen[s]) return;
      seen[s] = true;
      if (out.length < SHARE_MAX) out.push(s);
    });
    return out;
  }
  function parseShareHash(hash) {
    var h = String(hash || "");
    var i = h.indexOf("#");
    if (i >= 0) h = h.slice(i + 1);
    if (!h) return [];
    var parts = h.split("&");
    var raw = "";
    for (var j = 0; j < parts.length; j++) {
      if (parts[j].indexOf("share=") === 0) { raw = parts[j].slice(6); break; }
    }
    if (!raw) return [];
    try { raw = decodeURIComponent(raw); } catch (e) {}
    return sanitizeShareIds(raw.split(","));
  }
  function buildShareHash(ids) {
    var clean = sanitizeShareIds(ids);
    if (!clean.length) return "";
    return "#share=" + clean.map(function (id) { return encodeURIComponent(id); }).join(",");
  }
  function buildShareUrl(base, ids) {
    var b = String(base || "").split("#")[0];
    var hash = buildShareHash(ids);
    return hash ? b + hash : b;
  }
  function buildTweetIntent(text, url) {
    return "https://twitter.com/intent/tweet?text=" + encodeURIComponent(String(text || "")) +
      "&url=" + encodeURIComponent(String(url || ""));
  }
  function shareIdsToAdd(existing, shared) {
    var have = {};
    (existing || []).forEach(function (id) { have[String(id)] = true; });
    var add = [];
    sanitizeShareIds(shared).forEach(function (id) { if (!have[id]) add.push(id); });
    return add;
  }

  /* ------------------------------------------------------------------ 체크리스트 (순수 + 저장) */
  function defaultChecklist(lang) {
    var t = STR[lang === "ja" ? "ja" : "ko"];
    return CHECK_KEYS.map(function (k) { return { key: k, text: t[CHECK_STR[k]] }; });
  }
  function checksFor(stateChecks, id) {
    var all = stateChecks || {};
    var c = all[id];
    if (!c || typeof c !== "object") c = {};
    if (!c.done || typeof c.done !== "object") c.done = {};
    if (!Array.isArray(c.custom)) c.custom = [];
    all[id] = c;
    return c;
  }
  function loadCheckState() {
    try {
      var raw = localStorage.getItem(STORAGE_CHECKS);
      var o = JSON.parse(raw || "{}");
      return o && typeof o === "object" && !Array.isArray(o) ? o : {};
    } catch (e) { return {}; }
  }
  function saveCheckState(stateChecks) {
    try { localStorage.setItem(STORAGE_CHECKS, JSON.stringify(stateChecks || {})); } catch (e) {}
  }
  function checklistCounts(lang, cs) {
    var defs = defaultChecklist(lang);
    var total = defs.length + cs.custom.length;
    var done = 0;
    defs.forEach(function (d) { if (cs.done[d.key]) done += 1; });
    cs.custom.forEach(function (c) { if (c.done) done += 1; });
    return { done: done, total: total };
  }

  /* ------------------------------------------------------------------ iCal 저장 (순수 함수) */
  function icsEscape(text) {
    return String(text == null ? "" : text)
      .replace(/\\/g, "\\\\")
      .replace(/;/g, "\\;")
      .replace(/,/g, "\\,")
      .replace(/\r\n|\r|\n/g, "\\n");
  }
  function icsFold(line) {
    if (typeof TextEncoder === "undefined") return line;
    var enc = new TextEncoder();
    if (enc.encode(line).length <= 75) return line;
    var parts = [], cur = "", bytes = 0, limit = 75;
    for (var i = 0; i < line.length; i++) {
      var ch = line[i];
      var n = enc.encode(ch).length;
      if (cur && bytes + n > limit) {
        parts.push(cur);
        cur = "";
        bytes = 0;
        limit = 74;
      }
      cur += ch;
      bytes += n;
    }
    if (cur) parts.push(cur);
    return parts.join("\r\n ");
  }
  function icsUtcStamp(ms) {
    var d = new Date(ms);
    return d.getUTCFullYear() + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate()) +
      "T" + pad2(d.getUTCHours()) + pad2(d.getUTCMinutes()) + pad2(d.getUTCSeconds()) + "Z";
  }
  function joinSummary(artist, tour) {
    var a = String(artist || "").trim(), t = String(tour || "").trim();
    if (a && t && t.indexOf(a) < 0) return a + " — " + t;
    return a || t;
  }
  /* ⏳ 캘린더 메모 — ICS DESCRIPTION 끝에 붙인다.
     · 여러 날 공연(start !== end): 종일 일정 범위로 적히므로 그 뜻을 알린다.
     · 시간은 있는데 종료 시각이 데이터에 없으면(t1Verified 아님) 기본 2시간 추정임을 밝힌다. */
  function icsNotes(ev, lang) {
    var ja = lang === "ja";
    var cal = (ev && ev.cal) || {};
    var multi = !!(ev && ev.start && ev.end && ev.start !== ev.end);
    var notes = [];
    if (multi) {
      notes.push(ja
        ? "📅 複数日公演 — 初日から最終日まで終日予定で表示（各回の時間は公演詳細でご確認ください）"
        : "📅 여러 날 공연 — 첫날~마지막 날 종일 일정으로 표시 (회차별 시간은 공연 상세 확인)");
    }
    if (!cal.allday && !multi && ev.t1Verified !== true) {
      notes.push(ja
        ? "⏳ 終了時刻未定（仮2時間）— 公式案内確認"
        : "⏳ 종료 시각 미정(임시 2시간) — 공식 안내 확인");
    }
    return notes;
  }
  function icsLocalized(ev, lang) {
    var ja = lang === "ja";
    var title = joinSummary(ja ? ev.artistJa : ev.artistKo, ja ? ev.tourJa : ev.tourKo);
    var loc = (ja ? ev.venueJa : ev.venueKo) || "";
    var tm = (ja ? ev.timeJa : ev.timeKo) || "";
    var labels = ja
      ? { show: "🎤 公演", venue: "📍 会場", time: "🕒 時間", map: "🔗 地図" }
      : { show: "🎤 공연", venue: "📍 회장", time: "🕒 시간", map: "🔗 지도" };
    var lines = [];
    if (title) lines.push(labels.show + ": " + title);
    if (loc) lines.push(labels.venue + ": " + loc);
    if (tm) lines.push(labels.time + ": " + tm);
    if (ev.map) lines.push(labels.map + ": " + ev.map);
    icsNotes(ev, lang).forEach(function (n) { lines.push(n); });
    return { title: title, loc: loc, desc: lines.join("\n") };
  }
  function buildVCalendar(events, lang, nowMs) {
    var lines = [ICS_BEGIN, "VERSION:2.0",
      "PRODID:-//Oshiste//planner//" + (lang === "ja" ? "JA" : "KO"),
      "CALSCALE:GREGORIAN", "METHOD:PUBLISH"];
    var stamp = icsUtcStamp(nowMs || Date.now());
    (events || []).forEach(function (ev) {
      var cal = (ev && ev.cal) || {};
      if (!ev || !ev.id || !cal.start) return;
      var tx = icsLocalized(ev, lang);
      lines.push(ICS_EVENT_BEGIN,
        "UID:" + ev.id + "@oshiste",
        "DTSTAMP:" + stamp,
        (cal.allday ? "DTSTART;VALUE=DATE:" : "DTSTART:") + cal.start,
        (cal.allday ? "DTEND;VALUE=DATE:" : "DTEND:") + (cal.end || cal.start),
        "SUMMARY:" + icsEscape(tx.title),
        "LOCATION:" + icsEscape(tx.loc),
        "DESCRIPTION:" + icsEscape(tx.desc),
        "END:" + "VEVENT");
    });
    lines.push(ICS_END, "");
    return lines.map(icsFold).join("\r\n");
  }

  /* ------------------------------------------------------------------ 이벤트 표시 헬퍼 */
  function evArtist(ev, lang) { return (ev && (lang === "ja" ? ev.artistJa : ev.artistKo)) || ""; }
  /* 수집 출처 문구(옛 '자동 수집' 문구 + 새 출처 표기 출처: X / 出典：X · 공식 스케줄 / 公式スケジュール)는 카드 부제목으로 보여 주지 않는다. */
  var COLLECTOR_TOUR_RE = /포털\s*자동\s*수집|ポータル自動収集|아이돌라이브포타루|アイドルライブポータル|공식\s*스케줄\s*자동\s*수집|公式スケジュール自動収集|^출처:|^出典：|공식\s*스케줄$|公式スケジュール$/;
  function evTour(ev, lang) {
    var tour = (ev && (lang === "ja" ? ev.tourJa : ev.tourKo)) || "";
    return COLLECTOR_TOUR_RE.test(tour) ? "" : tour;
  }
  function evVenue(ev, lang) { return (ev && (lang === "ja" ? ev.venueJa : ev.venueKo)) || ""; }
  function evTime(ev, lang) { return (ev && (lang === "ja" ? ev.timeJa : ev.timeKo)) || ""; }
  function evCat(ev, lang) { return (ev && (lang === "ja" ? ev.catJa : ev.catKo)) || ""; }
  function evRegion(ev, lang) { return (ev && (lang === "ja" ? ev.regionJa : ev.regionKo)) || ""; }
  function reasonLabel(key) {
    var t = STR[state.lang] || STR.ko;
    if (key === "time") return t.reasonTime;
    if (key === "area") return t.reasonArea;
    return t.reasonDate;
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  /* ------------------------------------------------------------------ 브라우저 상태 */
  var state = {
    lang: "ko", loaded: false,
    events: [], byId: {}, favEvents: [], plan: null, months: [],
    calMonth: CAL_START, selectedDate: "", checks: {}, today: "",
    shared: false, shareIds: []
  };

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
    try {
      localStorage.setItem(LANG_PREF, lang);
      localStorage.setItem(LANG_ALT, lang);
    } catch (e) {}
  }
  function readFavIds() {
    var ids = [];
    try {
      for (var i = 0; i < localStorage.length; i++) {
        var k = localStorage.key(i);
        if (k && k.indexOf("fav:") === 0 && localStorage.getItem(k) === "1") ids.push(k.slice(4));
      }
    } catch (e) {}
    return ids;
  }

  function cur() { return STR[state.lang] || STR.ko; }

  function applyLang() {
    var lang = state.lang;
    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);
    document.title = cur().docTitle;
    var md = document.querySelector('meta[name="description"]');
    if (md) md.setAttribute("content", cur().metaDesc);
    var lt = document.getElementById("lang-toggle");
    if (lt) {
      lt.textContent = lang === "ja" ? "KO" : "JA";
      lt.setAttribute("aria-label", cur().ariaLang);
    }
    document.querySelectorAll("[data-ko][data-ja]").forEach(function (el) {
      el.textContent = el.getAttribute(lang === "ja" ? "data-ja" : "data-ko");
    });
  }

  function buildMonths() {
    var set = {};
    monthRange(CAL_START, CAL_END).forEach(function (m) { set[m] = 1; });
    state.favEvents.forEach(function (ev) {
      if (ev.start) set[ev.start.slice(0, 7)] = 1;
      if (ev.end) set[ev.end.slice(0, 7)] = 1;
    });
    return Object.keys(set).sort();
  }
  function pickDefaultDate() {
    if (state.favEvents.length) {
      if (state.plan.byDate[state.today]) return state.today;
      var dates = Object.keys(state.plan.byDate).sort();
      if (dates.length) return dates[0];
    }
    if (state.today >= (CAL_START + "-01") && state.today <= (CAL_END + "-31")) return state.today;
    return CAL_START + "-01";
  }

  function refresh(resetSelection) {
    // #share= 링크가 있으면 보기 전용 「공유받은 원정 일정」 미리보기로 전환한다.
    var hashIds = [];
    try { hashIds = parseShareHash(typeof location !== "undefined" ? location.hash : ""); } catch (e) { hashIds = []; }
    state.shareIds = hashIds;
    state.shared = hashIds.length > 0;
    var favIds = state.shared ? hashIds : readFavIds();
    var seen = {};
    state.favEvents = [];
    favIds.forEach(function (id) {
      var ev = state.byId[id];
      if (ev && !seen[id]) { seen[id] = true; state.favEvents.push(ev); }
    });
    state.favEvents.sort(compareEvents);
    state.plan = buildPlannerState(state.favEvents);
    state.months = buildMonths();

    if (resetSelection || !state.selectedDate) {
      state.selectedDate = pickDefaultDate();
      state.calMonth = state.selectedDate.slice(0, 7);
    } else if (state.favEvents.length && !state.plan.byDate[state.selectedDate]) {
      state.selectedDate = pickDefaultDate();
      state.calMonth = state.selectedDate.slice(0, 7);
    }
    if (state.months.indexOf(state.calMonth) < 0) {
      var tm = state.today.slice(0, 7);
      state.calMonth = state.months.indexOf(tm) >= 0 ? tm : state.months[0];
    }
    renderAll();
  }

  function renderAll() {
    if (!state.loaded) return;
    var t = cur();
    var favCountEl = document.getElementById("fav-count");
    if (favCountEl) favCountEl.textContent = state.shared ? (t.shareBadge + state.favEvents.length) : (t.favBadge + state.favEvents.length);

    // 공유받은 원정 일정 배너 / 보기 전용 전환
    var banner = document.getElementById("share-banner");
    if (banner) banner.hidden = !state.shared;
    if (state.shared) {
      var meta = document.getElementById("share-banner-meta");
      if (meta) meta.textContent = t.shareMeta(state.favEvents.length);
    }
    var chkCard = document.getElementById("checklist-card");
    if (chkCard) chkCard.hidden = state.shared;
    var expCard = document.querySelector(".export-card");
    if (expCard) expCard.hidden = state.shared;
    document.documentElement.classList.toggle("share-view", state.shared);

    var cellDates = Object.keys(state.plan.byDate || {});
    var warnDates = cellDates.filter(function (d) { return state.plan.byDate[d].pairs.length > 0; });
    var sf = document.getElementById("stat-fav");
    var sd = document.getElementById("stat-days");
    var sw = document.getElementById("stat-warn");
    if (sf) sf.textContent = String(state.favEvents.length);
    if (sd) sd.textContent = String(cellDates.length);
    if (sw) sw.textContent = String(warnDates.length);
    renderShareBar();

    var app = document.getElementById("planner-app");
    var empty = document.getElementById("empty-state");
    if (!state.favEvents.length) {
      if (app) app.hidden = true;
      if (empty) empty.hidden = false;
      return;
    }
    if (app) app.hidden = false;
    if (empty) empty.hidden = true;
    renderOverlapBanner();
    renderCalendar();
    renderDay();
    renderChecklist();
    renderExport();
  }

  function renderShareBar() {
    var t = cur();
    var copyBtn = document.getElementById("share-copy");
    var xLink = document.getElementById("share-x");
    var has = state.favEvents.length > 0;
    if (copyBtn) copyBtn.disabled = !has;
    if (xLink) {
      if (has) {
        var ids = state.favEvents.map(function (ev) { return ev.id; });
        var base = (typeof location !== "undefined") ? (location.origin + location.pathname) : "";
        xLink.href = buildTweetIntent(t.shareTweet(state.favEvents.length), buildShareUrl(base, ids));
        xLink.removeAttribute("aria-disabled");
        xLink.removeAttribute("tabindex");
      } else {
        xLink.href = "https://twitter.com/intent/tweet";
        xLink.setAttribute("aria-disabled", "true");
        xLink.setAttribute("tabindex", "-1");
      }
    }
  }

  var toastTimer = null;
  function showToast(message) {
    var el = document.getElementById("toast");
    if (!el) return;
    el.textContent = String(message || "");
    el.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.hidden = true; toastTimer = null; }, 2200);
  }

  function legacyCopy(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.top = "-1000px";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      if (ta.setSelectionRange) ta.setSelectionRange(0, text.length);
      var ok = document.execCommand("copy");
      ta.remove();
      return !!ok;
    } catch (e) { return false; }
  }
  function copyTextToClipboard(text) {
    if (typeof navigator !== "undefined" && navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text).then(function () { return true; }, function () { return legacyCopy(text); });
    }
    return Promise.resolve(legacyCopy(text));
  }
  function copyShareLink() {
    if (!state.favEvents.length) { showToast(cur().shareEmpty); return; }
    var base = (typeof location !== "undefined") ? (location.origin + location.pathname) : "";
    var url = buildShareUrl(base, state.favEvents.map(function (ev) { return ev.id; }));
    copyTextToClipboard(url).then(function (ok) {
      showToast(ok ? cur().shareCopied : cur().shareFailed);
    });
  }
  function addSharedToPlanner() {
    var valid = (state.shareIds || []).filter(function (id) { return !!state.byId[id]; });
    if (!valid.length) { showToast(cur().shareAddedNone); return; }
    var toAdd = shareIdsToAdd(readFavIds(), valid);
    toAdd.forEach(function (id) { try { localStorage.setItem("fav:" + id, "1"); } catch (e) {} });
    try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { location.hash = ""; }
    state.shared = false;
    state.shareIds = [];
    refresh(true);
    showToast(cur().shareAdded(valid.length));
  }

  function renderOverlapBanner() {
    var banner = document.getElementById("overlap-banner");
    var list = document.getElementById("overlap-list");
    if (!banner || !list) return;
    var dates = Object.keys(state.plan.byDate).filter(function (d) {
      return state.plan.byDate[d].pairs.length > 0;
    }).sort();
    if (!dates.length) { banner.hidden = true; list.innerHTML = ""; return; }
    banner.hidden = false;
    list.innerHTML = "";
    dates.forEach(function (d) {
      state.plan.byDate[d].pairs.forEach(function (p) {
        var li = document.createElement("li");
        var btn = document.createElement("button");
        btn.type = "button";
        btn.className = "o-date";
        btn.setAttribute("data-goto", d);
        btn.textContent = formatDate(d, state.lang);
        var detail = document.createElement("span");
        detail.className = "o-detail";
        var a = state.plan.eventById[p.a], b = state.plan.eventById[p.b];
        detail.textContent = p.reasons.map(reasonLabel).join(" · ") + " — " + evArtist(a, state.lang) + cur().pairSep + evArtist(b, state.lang);
        li.appendChild(btn);
        li.appendChild(detail);
        list.appendChild(li);
      });
    });
  }

  function countFavInMonth(ym) {
    var n = 0;
    state.favEvents.forEach(function (ev) {
      if (ev.start && ev.start.slice(0, 7) === ym) n += 1;
    });
    return n;
  }

  function renderCalendar() {
    var t = cur();
    var title = document.getElementById("cal-title");
    var monthsEl = document.getElementById("cal-months");
    var wkEl = document.getElementById("cal-weekdays");
    var grid = document.getElementById("cal-grid");
    var prev = document.getElementById("cal-prev");
    var next = document.getElementById("cal-next");
    if (!title || !monthsEl || !wkEl || !grid) return;

    title.textContent = monthTitle(state.calMonth, state.lang);
    var idx = state.months.indexOf(state.calMonth);
    if (prev) { prev.disabled = idx <= 0; prev.setAttribute("aria-label", t.calPrevAria); }
    if (next) { next.disabled = idx < 0 || idx >= state.months.length - 1; next.setAttribute("aria-label", t.calNextAria); }

    monthsEl.innerHTML = "";
    state.months.forEach(function (ym) {
      var b = document.createElement("button");
      b.type = "button";
      var cnt = countFavInMonth(ym);
      b.className = "month-chip" + (ym === state.calMonth ? " active" : "") + (cnt ? " has-fav" : "");
      b.setAttribute("data-month", ym);
      b.setAttribute("role", "tab");
      b.setAttribute("aria-selected", ym === state.calMonth ? "true" : "false");
      b.textContent = monthChip(ym, state.lang) + (cnt ? " " + cnt + t.monthUnit : "");
      monthsEl.appendChild(b);
    });

    wkEl.innerHTML = "";
    WDAYS[state.lang === "ja" ? "ja" : "ko"].forEach(function (w, i) {
      var s = document.createElement("span");
      s.textContent = w;
      if (i === 0) s.className = "sun";
      if (i === 6) s.className = "sat";
      wkEl.appendChild(s);
    });

    grid.innerHTML = "";
    monthGrid(state.calMonth).forEach(function (dstr) {
      if (!dstr) {
        var blank = document.createElement("span");
        blank.className = "cal-blank";
        blank.setAttribute("aria-hidden", "true");
        grid.appendChild(blank);
        return;
      }
      var cell = state.plan.byDate[dstr];
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "cal-day";
      btn.setAttribute("data-date", dstr);
      var p = parseYmd(dstr);
      var dow = new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay();
      if (dow === 0) btn.classList.add("sun");
      if (dow === 6) btn.classList.add("sat");
      if (dstr === state.today) btn.classList.add("today");
      if (dstr === state.selectedDate) btn.classList.add("selected");
      if (cell) btn.classList.add("has-event");
      if (cell && cell.pairs.length) btn.classList.add("has-overlap");

      var num = document.createElement("span");
      num.className = "dnum";
      num.textContent = String(p.d);
      btn.appendChild(num);

      var dots = document.createElement("span");
      dots.className = "dots";
      if (cell) {
        var pink = Math.min(cell.startCount, 3);
        var mint = Math.min(cell.contCount, 3);
        for (var i = 0; i < pink; i++) {
          var a = document.createElement("i"); a.className = "dot pink"; dots.appendChild(a);
        }
        for (var j = 0; j < mint; j++) {
          var b2 = document.createElement("i"); b2.className = "dot mint"; dots.appendChild(b2);
        }
      }
      btn.appendChild(dots);

      if (cell && cell.pairs.length) {
        var wm = document.createElement("span");
        wm.className = "warn-mark";
        wm.setAttribute("aria-hidden", "true");
        wm.textContent = "⚠️";
        btn.appendChild(wm);
      }
      var aria = formatDate(dstr, state.lang);
      if (cell) aria += " · " + t.calDayAria + cell.events.length + t.monthUnit;
      if (cell && cell.pairs.length) aria += " · " + t.overlapBadge;
      btn.setAttribute("aria-label", aria);
      grid.appendChild(btn);
    });
  }

  function eventCardHtml(ev, date) {
    var t = cur(), lang = state.lang;
    var reasons = reasonsForEventOnDate(state.plan, date, ev.id);
    var warns = reasons.map(reasonLabel);
    var artist = evArtist(ev, lang), tour = evTour(ev, lang), venue = evVenue(ev, lang), tm = evTime(ev, lang);
    var html = '<article class="ev-card' + (reasons.length ? ' overlap' : '') + '" data-id="' + esc(ev.id) + '">';
    html += '<h3 class="ev-artist">' + esc(artist) + '</h3>';
    if (tour) html += '<p class="ev-tour">' + esc(tour) + '</p>';
    html += '<div class="ev-pills">';
    if (evCat(ev, lang)) html += '<span class="pill cat">' + esc(evCat(ev, lang)) + '</span>';
    if (evRegion(ev, lang)) html += '<span class="pill region">' + esc(evRegion(ev, lang)) + '</span>';
    if (ev.nook) html += '<span class="pill nook">' + esc(t.nookPill) + '</span>';
    if (warns.length) html += '<span class="pill warn">' + esc(t.overlapBadge) + ' · ' + esc(warns.join(" · ")) + '</span>';
    html += '</div>';
    html += '<div class="ev-meta">';
    html += '<div class="row"><span class="lbl">' + esc(t.dateLabel) + '</span><span class="val">' + esc(formatRange(ev, lang)) + '</span></div>';
    html += '<div class="row"><span class="lbl">' + esc(t.timeLabel) + '</span><span class="val">' + esc(tm || t.alldayTime) + '</span></div>';
    if (venue) html += '<div class="row"><span class="lbl">' + esc(t.venueLabel) + '</span><span class="val">' + esc(venue) + '</span></div>';
    html += '</div>';
    html += '<div class="ev-actions">';
    if (ev.map) html += '<a class="btn-mini map" href="' + esc(ev.map) + '" target="_blank" rel="noopener noreferrer">' + esc(t.mapLabel) + '</a>';
    html += '<button class="btn-mini ics" type="button" data-ics="' + esc(ev.id) + '">' + esc(t.icsLabel) + '</button>';
    html += '<a class="btn-mini check" href="#chk-' + esc(ev.id) + '">' + esc(t.checkJump) + '</a>';
    if (!state.shared) html += '<button class="btn-mini unfav" type="button" data-unfav="' + esc(ev.id) + '">' + esc(t.unfavBtn) + '</button>';
    html += '</div></article>';
    return html;
  }

  function renderDay() {
    var t = cur();
    var titleEl = document.getElementById("day-title");
    var listEl = document.getElementById("day-list");
    if (!titleEl || !listEl) return;
    var d = state.selectedDate;
    var cell = state.plan.byDate[d];
    titleEl.textContent = formatDate(d, state.lang) + t.dayTitleSuffix;
    if (!cell || !cell.events.length) {
      listEl.innerHTML = '<p class="day-empty">' + esc(t.dayEmpty) + '</p>';
      return;
    }
    var html = "";
    cell.events.forEach(function (ev) { html += eventCardHtml(ev, d); });
    listEl.innerHTML = html;
  }

  function chkItemHtml(evId, key, text, isDone, cid) {
    var t = cur();
    var html = '<li class="chk-item' + (isDone ? ' done' : '') + '"' + (cid ? ' data-custom="1"' : '') + '>';
    html += '<input type="checkbox" data-chk-toggle="' + esc(evId) + '"' + (key ? ' data-key="' + esc(key) + '"' : '') +
      (cid ? ' data-cid="' + esc(cid) + '"' : '') + (isDone ? ' checked' : '') + ' aria-label="' + esc(text) + '">';
    html += '<span class="chk-text">' + esc(text) + '</span>';
    if (cid) html += '<button type="button" class="chk-del" data-chk-del="' + esc(evId) + '" data-cid="' + esc(cid) + '" aria-label="' + esc(t.chkDelAria) + '">✕</button>';
    html += '</li>';
    return html;
  }

  function renderChecklist() {
    var t = cur();
    var listEl = document.getElementById("checklist-list");
    if (!listEl) return;
    var html = "";
    state.favEvents.forEach(function (ev) {
      var cs = checksFor(state.checks, ev.id);
      var defs = defaultChecklist(state.lang);
      var counts = checklistCounts(state.lang, cs);
      html += '<div class="chk-ev" id="chk-' + esc(ev.id) + '" data-chk="' + esc(ev.id) + '">';
      html += '<div class="chk-head"><div><h3 class="chk-title">' + esc(evArtist(ev, state.lang)) + '</h3>';
      var venue = evVenue(ev, state.lang);
      html += '<p class="chk-sub">' + esc(formatRange(ev, state.lang)) + (venue ? ' · ' + esc(venue) : '') + '</p></div>';
      html += '<span class="chk-progress">' + esc(counts.done + "/" + counts.total) + '</span></div>';
      html += '<ul class="chk-items">';
      defs.forEach(function (d) { html += chkItemHtml(ev.id, d.key, d.text, !!cs.done[d.key], null); });
      cs.custom.forEach(function (c) { html += chkItemHtml(ev.id, null, c.text, !!c.done, c.id); });
      html += '</ul>';
      html += '<div class="chk-add"><input type="text" data-chk-input="' + esc(ev.id) + '" maxlength="60" autocomplete="off" placeholder="' + esc(t.chkAddPlaceholder) + '">';
      html += '<button type="button" data-chk-add="' + esc(ev.id) + '">' + esc(t.chkAddBtn) + '</button></div>';
      html += '</div>';
    });
    listEl.innerHTML = html;
  }

  function updateChkProgress(evId) {
    var el = document.querySelector('.chk-ev[data-chk="' + evId + '"]');
    if (!el) return;
    var cs = checksFor(state.checks, evId);
    var counts = checklistCounts(state.lang, cs);
    var p = el.querySelector(".chk-progress");
    if (p) p.textContent = counts.done + "/" + counts.total;
  }

  function renderExport() {
    var btn = document.getElementById("export-all");
    if (!btn) return;
    btn.textContent = cur().exportBtn;
    btn.disabled = !state.favEvents.length;
  }

  function downloadText(filename, text, mime) {
    var blob = new Blob([text], { type: mime });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(function () { try { URL.revokeObjectURL(url); } catch (e) {} }, 5000);
  }

  function addCustomCheck(evId) {
    var input = document.querySelector('input[data-chk-input="' + evId + '"]');
    if (!input) return;
    var text = String(input.value || "").trim();
    if (!text) { input.focus(); return; }
    var cs = checksFor(state.checks, evId);
    cs.custom.push({ id: "c" + Date.now() + Math.random().toString(36).slice(2, 6), text: text, done: false });
    saveCheckState(state.checks);
    renderChecklist();
    var again = document.querySelector('input[data-chk-input="' + evId + '"]');
    if (again) again.focus();
  }

  function bindEvents() {
    var langBtn = document.getElementById("lang-toggle");
    if (langBtn) {
      langBtn.addEventListener("click", function () {
        state.lang = state.lang === "ja" ? "ko" : "ja";
        writeLang(state.lang);
        applyLang();
        renderAll();
      });
    }
    var retry = document.getElementById("retry-btn");
    if (retry) retry.addEventListener("click", function () { loadAndRender(); });

    var calMonths = document.getElementById("cal-months");
    if (calMonths) calMonths.addEventListener("click", function (e) {
      var b = e.target.closest("[data-month]");
      if (!b) return;
      state.calMonth = b.getAttribute("data-month");
      renderCalendar();
    });
    var prev = document.getElementById("cal-prev");
    if (prev) prev.addEventListener("click", function () {
      var i = state.months.indexOf(state.calMonth);
      if (i > 0) { state.calMonth = state.months[i - 1]; renderCalendar(); }
    });
    var next = document.getElementById("cal-next");
    if (next) next.addEventListener("click", function () {
      var i = state.months.indexOf(state.calMonth);
      if (i >= 0 && i < state.months.length - 1) { state.calMonth = state.months[i + 1]; renderCalendar(); }
    });
    var grid = document.getElementById("cal-grid");
    if (grid) grid.addEventListener("click", function (e) {
      var b = e.target.closest(".cal-day[data-date]");
      if (!b) return;
      state.selectedDate = b.getAttribute("data-date");
      var ym = state.selectedDate.slice(0, 7);
      if (state.months.indexOf(ym) >= 0) state.calMonth = ym;
      renderCalendar();
      renderDay();
    });
    var overlapList = document.getElementById("overlap-list");
    if (overlapList) overlapList.addEventListener("click", function (e) {
      var b = e.target.closest("[data-goto]");
      if (!b) return;
      state.selectedDate = b.getAttribute("data-goto");
      var ym = state.selectedDate.slice(0, 7);
      if (state.months.indexOf(ym) >= 0) state.calMonth = ym;
      renderCalendar();
      renderDay();
      var dayCard = document.getElementById("day-card");
      if (dayCard && dayCard.scrollIntoView) dayCard.scrollIntoView({ block: "start", behavior: "smooth" });
    });

    function handleDayClick(e) {
      var icsBtn = e.target.closest("[data-ics]");
      if (icsBtn) {
        var ev = state.byId[icsBtn.getAttribute("data-ics")];
        if (ev) downloadText(ev.id + ICS_EXT, buildVCalendar([ev], state.lang, Date.now()), ICS_MIME);
        return;
      }
      var unfavBtn = e.target.closest("[data-unfav]");
      if (unfavBtn) {
        var id = unfavBtn.getAttribute("data-unfav");
        try { localStorage.removeItem("fav:" + id); } catch (err) {}
        refresh(false);
      }
    }
    var dayList = document.getElementById("day-list");
    if (dayList) dayList.addEventListener("click", handleDayClick);

    var exportBtn = document.getElementById("export-all");
    if (exportBtn) exportBtn.addEventListener("click", function () {
      if (!state.favEvents.length) return;
      downloadText(cur().exportFile + ICS_EXT, buildVCalendar(state.favEvents, state.lang, Date.now()), ICS_MIME);
    });

    var shareCopy = document.getElementById("share-copy");
    if (shareCopy) shareCopy.addEventListener("click", function () { copyShareLink(); });
    var shareAdd = document.getElementById("share-add-btn");
    if (shareAdd) shareAdd.addEventListener("click", function () { addSharedToPlanner(); });
    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("hashchange", function () { if (state.loaded) refresh(true); });
    }

    var chkList = document.getElementById("checklist-list");
    if (chkList) {
      chkList.addEventListener("change", function (e) {
        var cb = e.target.closest("input[data-chk-toggle]");
        if (!cb) return;
        var id = cb.getAttribute("data-chk-toggle");
        var key = cb.getAttribute("data-key");
        var cid = cb.getAttribute("data-cid");
        var cs = checksFor(state.checks, id);
        if (key) cs.done[key] = !!cb.checked;
        else if (cid) {
          for (var i = 0; i < cs.custom.length; i++) {
            if (cs.custom[i].id === cid) { cs.custom[i].done = !!cb.checked; break; }
          }
        }
        saveCheckState(state.checks);
        var li = cb.closest(".chk-item");
        if (li) li.classList.toggle("done", !!cb.checked);
        updateChkProgress(id);
      });
      chkList.addEventListener("click", function (e) {
        var del = e.target.closest("[data-chk-del]");
        if (del) {
          var id = del.getAttribute("data-chk-del");
          var cid = del.getAttribute("data-cid");
          var cs = checksFor(state.checks, id);
          cs.custom = cs.custom.filter(function (c) { return c.id !== cid; });
          saveCheckState(state.checks);
          renderChecklist();
          return;
        }
        var add = e.target.closest("[data-chk-add]");
        if (add) addCustomCheck(add.getAttribute("data-chk-add"));
      });
      chkList.addEventListener("keydown", function (e) {
        if (e.key !== "Enter") return;
        var input = e.target.closest("input[data-chk-input]");
        if (!input) return;
        e.preventDefault();
        addCustomCheck(input.getAttribute("data-chk-input"));
      });
    }

    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("storage", function (e) {
        if (!e || e.key === null || String(e.key).indexOf("fav:") === 0 || e.key === STORAGE_CHECKS) {
          state.checks = loadCheckState();
          refresh(false);
        }
      });
    }
  }

  function loadAndRender() {
    var loading = document.getElementById("loading");
    var errorBox = document.getElementById("load-error");
    var app = document.getElementById("planner-app");
    var empty = document.getElementById("empty-state");
    if (loading) loading.hidden = false;
    if (errorBox) errorBox.hidden = true;
    if (app) app.hidden = true;
    if (empty) empty.hidden = true;
    fetch("data/idol_planner_events_web.json", { cache: "no-cache" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (doc) {
        var list = doc && Array.isArray(doc.events) ? doc.events : [];
        state.events = list;
        state.byId = {};
        list.forEach(function (ev) { if (ev && ev.id) state.byId[ev.id] = ev; });
        state.loaded = true;
        if (loading) loading.hidden = true;
        refresh(true);
      })
      .catch(function () {
        if (loading) loading.hidden = true;
        if (errorBox) errorBox.hidden = false;
      });
  }

  function init() {
    state.lang = readLang();
    state.today = jstTodayStr(Date.now());
    state.checks = loadCheckState();
    applyLang();
    bindEvents();
    loadAndRender();
  }

  /* 테스트(오프라인)에서 순수 함수에 접근할 수 있게 노출 */
  if (typeof window !== "undefined") {
    window.PlannerCore = {
      STR: STR,
      CHECK_KEYS: CHECK_KEYS,
      WDAYS: WDAYS,
      pad2: pad2, parseYmd: parseYmd, addDaysStr: addDaysStr, jstTodayStr: jstTodayStr,
      formatDate: formatDate, formatRange: formatRange,
      monthRange: monthRange, monthGrid: monthGrid, monthTitle: monthTitle, monthChip: monthChip,
      timeToMinutes: timeToMinutes, eventTimeRange: eventTimeRange, pairOverlapReasons: pairOverlapReasons,
      eventActiveDates: eventActiveDates, compareEvents: compareEvents,
      buildPlannerState: buildPlannerState, reasonsForEventOnDate: reasonsForEventOnDate,
      defaultChecklist: defaultChecklist, checksFor: checksFor, checklistCounts: checklistCounts,
      icsEscape: icsEscape, icsFold: icsFold, icsUtcStamp: icsUtcStamp, joinSummary: joinSummary,
      evTour: evTour,
      icsLocalized: icsLocalized, icsNotes: icsNotes, buildVCalendar: buildVCalendar,
      SHARE_MAX: SHARE_MAX, sanitizeShareIds: sanitizeShareIds, parseShareHash: parseShareHash,
      buildShareHash: buildShareHash, buildShareUrl: buildShareUrl, buildTweetIntent: buildTweetIntent,
      shareIdsToAdd: shareIdsToAdd
    };
  }

  if (typeof document === "undefined" || !document.getElementById) return;
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
