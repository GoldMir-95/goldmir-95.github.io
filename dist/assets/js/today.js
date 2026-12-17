/* NEXA — 오늘의 NEXA (P1 #08, 의존성 없음)
   홈 상단의 요약 바(미사용 쿠폰 · 오늘 일정 · 남은 숙제 · 신규 소식)를 이 브라우저 기준으로 다시 셉니다.

   · 빌드가 페이지에 심어 둔 data-today-data(JSON)에서 사이트의 실제 데이터를 읽습니다.
       codes:  [태그, slug, 코드]      — 만료되지 않은 리딤 코드
       events: [slug, 시작, 끝]        — 게임 캘린더 일정
       news:   [slug, 날짜]            — 업데이트 피드
       tasks:  { slug: { d: [키...], w: [키...] } } — MY NEXA 숙제 목록
   · 즐겨찾기(nexa:favs:v1)가 있으면 '내 게임' 기준으로, 없으면 '전체 게임' 기준으로 셉니다.
   · 쿠폰은 nexa:codes:used(사용 완료), 숙제는 nexa:my:tasks:v1(체크)을 빼고 셉니다.
   · 계산에 쓰는 값은 모두 이 브라우저의 localStorage 뿐이고, 서버로 보내지 않습니다. */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var USED_KEY = "nexa:codes:used";
  var TASKS_KEY = "nexa:my:tasks:v1";

  function read(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      if (raw === null || raw === undefined || raw === "") return fallback;
      var value = JSON.parse(raw);
      return value === null || value === undefined ? fallback : value;
    } catch (error) {
      return fallback;
    }
  }

  function favourites() {
    var list = read(FAV_KEY, []);
    if (!Array.isArray(list)) return [];
    return list.filter(function (item) { return item && item.slug; });
  }

  function pad(value) { return value < 10 ? "0" + value : "" + value; }

  /* 한국 시간 기준 날짜 조각 — MY NEXA(my/index.html)와 같은 기준을 씁니다. */
  var KST = null;
  try {
    KST = new Intl.DateTimeFormat("en-US", {
      timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", hour12: false
    });
  } catch (error) { KST = null; }

  function kstParts(date) {
    var day = date || new Date();
    if (!KST) {
      return { y: day.getFullYear(), m: pad(day.getMonth() + 1), d: pad(day.getDate()), h: day.getHours() };
    }
    var parts = KST.formatToParts(day);
    var out = {};
    for (var i = 0; i < parts.length; i += 1) out[parts[i].type] = parts[i].value;
    return { y: out.year, m: out.month, d: out.day, h: Number(out.hour) };
  }

  /* 일일 초기화 시각(00시·04시)을 반영한 '오늘' */
  function periodDay(resetHour, date) {
    var p = kstParts(date);
    var stamp = Date.UTC(Number(p.y), Number(p.m) - 1, Number(p.d));
    if (p.h < resetHour) stamp -= 86400000;
    var s = new Date(stamp);
    return s.getUTCFullYear() + "-" + pad(s.getUTCMonth() + 1) + "-" + pad(s.getUTCDate());
  }

  /* 월요일 시작 주 */
  function periodWeek(dayText) {
    var bits = String(dayText).split("-");
    var stamp = Date.UTC(Number(bits[0]), Number(bits[1]) - 1, Number(bits[2]));
    var dow = new Date(stamp).getUTCDay();
    var back = (dow + 6) % 7;
    var s = new Date(stamp - back * 86400000);
    return s.getUTCFullYear() + "-" + pad(s.getUTCMonth() + 1) + "-" + pad(s.getUTCDate());
  }

  function todayText() {
    var p = kstParts(new Date());
    return p.y + "-" + p.m + "-" + p.d;
  }

  function root() {
    var el = document.querySelector("[data-today-data]");
    return el || null;
  }

  function payload() {
    var el = root();
    if (!el) return null;
    var text = el.textContent || el.innerHTML || "";
    if (!text) return null;
    try { return JSON.parse(text); } catch (error) { return null; }
  }

  function addDays(dayStr, days) {
    var bits = String(dayStr || "").split("-");
    if (bits.length < 3) return "";
    var stamp = Date.UTC(Number(bits[0]), Number(bits[1]) - 1, Number(bits[2])) + days * 86400000;
    var d = new Date(stamp);
    return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate());
  }

  function setValue(key, value, missing) {
    var el = document.querySelector('[data-today-value="' + key + '"]');
    if (!el) return;
    el.textContent = missing ? "—" : String(value);
    var tile = el.closest ? el.closest("[data-today-tile]") : null;
    if (tile) {
      var state = missing ? "missing" : (value > 0 ? "active" : "zero");
      if (tile.setAttribute) tile.setAttribute("data-today-state", state);
      tile.className = String(tile.className || "").replace(/\s*is-empty/g, "").replace(/\s*is-missing/g, "")
        + (missing ? " is-missing" : (value > 0 ? "" : " is-empty"));
      var card = document.querySelector("[data-today-card]");
      var missingText = card && card.getAttribute ? (card.getAttribute("data-label-missing") || "") : "";
      if (missing && missingText && tile.setAttribute) tile.setAttribute("title", missingText);
    }
  }

  function apply() {
    var data = payload();
    if (!data) return;
    var today = data.date || todayText();
    var soonLimit = addDays(today, 7);
    var favs = favourites();
    var scope = favs.length ? favs.map(function (item) { return String(item.slug); }) : null;

    function inScope(slug) {
      if (!scope) return true;
      return scope.indexOf(String(slug)) >= 0;
    }

    /* --- 1) 미사용 쿠폰 + 7일 내 만료 임박(확인된 만료일이 있는 코드만) --- */
    var expiringSoon = 0;
    if (data.codes !== null && data.codes !== undefined) {
      var used = read(USED_KEY, {}) || {};
      var codes = 0;
      for (var i = 0; i < data.codes.length; i += 1) {
        var entry = data.codes[i] || [];
        if (!inScope(entry[1])) continue;
        if (used[entry[0] + ":" + entry[2]]) continue;
        codes += 1;
        var endsDay = String(entry[3] || "").slice(0, 10);
        if (endsDay && soonLimit && endsDay >= today && endsDay <= soonLimit) {
          expiringSoon += 1;
        }
      }
      setValue("codes", codes, false);
    } else {
      setValue("codes", 0, true);
    }

    /* --- 2) 오늘 일정 + 진행 중 이벤트/픽업 --- */
    var ongoingEvents = 0;
    if (data.events !== null && data.events !== undefined) {
      var events = 0;
      for (var j = 0; j < data.events.length; j += 1) {
        var row = data.events[j] || [];
        if (!inScope(row[0])) continue;
        var start = String(row[1] || "").slice(0, 10);
        var end = String(row[2] || row[1] || "").slice(0, 10);
        if (start <= today && today <= end) {
          events += 1;
          var kind = String(row[3] || "");
          if (kind === "event" || kind === "banner") ongoingEvents += 1;
        }
      }
      setValue("events", events, false);
    } else {
      setValue("events", 0, true);
    }

    /* --- 3) 남은 숙제 --- */
    if (data.tasks !== null && data.tasks !== undefined) {
      var stored = read(TASKS_KEY, null);
      var store = stored && typeof stored === "object" && !Array.isArray(stored) ? stored : {};
      var resetHour = store.reset === "00" ? 0 : 4;
      var dayKey = periodDay(resetHour, new Date());
      var weekKey = periodWeek(dayKey);
      var dailyDone = store.dailyKey === dayKey && store.dailyDone ? store.dailyDone : {};
      var weeklyDone = store.weeklyKey === weekKey && store.weeklyDone ? store.weeklyDone : {};

      /* MY NEXA 에서 켜 둔 게임이 먼저, 없으면 즐겨찾기 중 숙제가 있는 게임, 그것도 없으면 기본값 */
      var games = [];
      var enabled = store.games && typeof store.games === "object" ? store.games : null;
      if (enabled) {
        for (var slug in enabled) {
          if (enabled[slug] && data.tasks[slug]) games.push(slug);
        }
      }
      if (!games.length && scope) {
        for (var s = 0; s < scope.length; s += 1) {
          if (data.tasks[scope[s]]) games.push(scope[s]);
        }
      }
      if (!games.length) games = data.taskDefault || [];

      var left = 0;
      for (var g = 0; g < games.length; g += 1) {
        var catalog = data.tasks[games[g]];
        if (!catalog) continue;
        var daily = catalog.d || [];
        var weekly = catalog.w || [];
        for (var d = 0; d < daily.length; d += 1) {
          if (!dailyDone[games[g] + ":" + daily[d]]) left += 1;
        }
        for (var w = 0; w < weekly.length; w += 1) {
          if (!weeklyDone[games[g] + ":" + weekly[w]]) left += 1;
        }
      }
      setValue("tasks", left, false);
    } else {
      setValue("tasks", 0, true);
    }

    /* --- 4) 신규 소식 --- */
    if (data.news !== null && data.news !== undefined) {
      var news = 0;
      for (var k = 0; k < data.news.length; k += 1) {
        var item = data.news[k] || [];
        if (!inScope(item[0])) continue;
        if (String(item[1] || "").slice(0, 10) === today) news += 1;
      }
      setValue("news", news, false);
    } else {
      setValue("news", 0, true);
    }

    /* --- 기준 표시 + 확인 가능한 만료 임박/진행 중 이벤트 보조 칩 --- */
    var card = document.querySelector("[data-today-card]");
    var scopeEl = document.querySelector("[data-today-scope]");
    if (scopeEl && card) {
      var template = card.getAttribute("data-label-mine") || "{n}";
      var allLabel = card.getAttribute("data-label-all") || "";
      if (scope && scope.length) {
        scopeEl.textContent = template.replace("{n}", String(scope.length));
        scopeEl.hidden = false;
      } else if (allLabel) {
        scopeEl.textContent = allLabel;
        scopeEl.hidden = false;
      }
    }
    var expEl = document.querySelector("[data-today-expiring]");
    if (expEl && card) {
      var expTpl = card.getAttribute("data-label-expiring") || "{n}";
      if (expiringSoon > 0) {
        expEl.textContent = expTpl.replace("{n}", String(expiringSoon));
        expEl.hidden = false;
      } else {
        expEl.hidden = true;
      }
    }
    var onEl = document.querySelector("[data-today-ongoing]");
    if (onEl && card) {
      var onTpl = card.getAttribute("data-label-ongoing") || "{n}";
      if (ongoingEvents > 0) {
        onEl.textContent = onTpl.replace("{n}", String(ongoingEvents));
        onEl.hidden = false;
      } else {
        onEl.hidden = true;
      }
    }
  }

  apply();

  /* 즐겨찾기·사용 표시가 바뀌면 다시 셉니다 (다른 탭의 storage 이벤트 포함). */
  function onChange(event) {
    if (event && event.key && event.key !== FAV_KEY && event.key !== USED_KEY && event.key !== TASKS_KEY) return;
    apply();
  }
  try {
    if (window && typeof window.addEventListener === "function") {
      window.addEventListener("storage", onChange);
      window.addEventListener("nexa:favs", apply);
    }
  } catch (error) {}
  try {
    if (document && typeof document.addEventListener === "function") {
      document.addEventListener("nexa:today", apply);
    }
  } catch (error) {}

  window.__NEXATODAY__ = { apply: apply, periodDay: periodDay, periodWeek: periodWeek };
})();
