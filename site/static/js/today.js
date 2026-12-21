/* NEXA — 오늘의 NEXA (P1 #08, 의존성 없음)
   홈 상단의 요약 바(미사용 쿠폰 · 오늘 일정 · 남은 숙제 · 신규 소식)를 이 브라우저 기준으로 다시 셉니다.

   · 빌드가 페이지에 심어 둔 data-today-data(JSON)에서 사이트의 실제 데이터를 읽습니다.
       codes:  [태그, slug, 코드, 만료시각/일, 상태] — 공식 확인 코드(현재 시각 기준 재판정)
       events: [slug, 시작, 끝, 유형]                — 게임 캘린더 일정
       news:   [slug, 날짜]                          — 업데이트 피드
       tasks:  { slug: { d: [키...], w: [키...] } }  — MY NEXA 숙제 목록
   · 즐겨찾기(nexa:favs:v1)가 있으면 '내 게임' 기준으로, 없으면 '전체 게임' 기준으로 셉니다.
   · 쿠폰은 nexa:codes:used(사용 완료)와 현재 시각 만료·상태(official_active)를 반영합니다(B-19).
   · 숙제는 MY NEXA v2(게임별 dayKeys·weekKeys)와 v1(dailyKey·weeklyKey)을 모두 호환합니다(B-18).
   · 계산에 쓰는 값은 모두 이 브라우저의 localStorage 뿐이고, 서버로 보내지 않습니다. */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var USED_KEY = "nexa:codes:used";
  var TASKS_KEY = "nexa:my:tasks:v1";
  var KST_OFFSET_MS = 9 * 3600000;

  /* MY NEXA(site/extra/my/index.html)와 동일한 게임별 서버 초기화 규칙 */
  var SERVER_REGIONS = { asia: 8, america: -5, europe: 1 };
  var RESET_RULES = {
    "silver-palace": { serverHour: 4, mode: "region" },
    "genshin": { serverHour: 4, mode: "region" },
    "wuwa": { serverHour: 4, mode: "region" },
    "starrail": { serverHour: 4, mode: "region" },
    "lol": { serverHour: 0, mode: "kst" },
    "tft": { serverHour: 0, mode: "kst" }
  };

  function isPlainObject(value) {
    return !!(value && typeof value === "object" && !Array.isArray(value));
  }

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

  /* 한국 시간(KST, UTC+9 고정 — 일광 절약 시간 없음) 부품 */
  function kstParts(date) {
    var ms = date && typeof date.getTime === "function" ? date.getTime() : Date.now();
    var d = new Date(ms + KST_OFFSET_MS);
    return {
      y: String(d.getUTCFullYear()),
      m: pad(d.getUTCMonth() + 1),
      d: pad(d.getUTCDate()),
      h: d.getUTCHours(),
      mi: d.getUTCMinutes()
    };
  }

  function dayNumOf(y, m, d) { return Date.UTC(Number(y), Number(m) - 1, Number(d)); }

  function todayNum(date) {
    var p = kstParts(date);
    return dayNumOf(p.y, p.m, p.d);
  }

  /* 일일 초기화 시각(게임별·지역별 KST 시각)을 반영한 '오늘' */
  function periodDay(resetHour, date) {
    var p = kstParts(date);
    var stamp = Date.UTC(Number(p.y), Number(p.m) - 1, Number(p.d));
    if (p.h < resetHour) stamp -= 86400000;
    var s = new Date(stamp);
    return s.getUTCFullYear() + "-" + pad(s.getUTCMonth() + 1) + "-" + pad(s.getUTCDate());
  }

  /* 월요일 시작 주 */
  function periodWeek(dayText) {
    var bits = String(dayText || "").split("-");
    if (bits.length < 3) return "";
    var stamp = Date.UTC(Number(bits[0]), Number(bits[1]) - 1, Number(bits[2]));
    var dow = new Date(stamp).getUTCDay();
    var back = (dow + 6) % 7;
    var s = new Date(stamp - back * 86400000);
    return s.getUTCFullYear() + "-" + pad(s.getUTCMonth() + 1) + "-" + pad(s.getUTCDate());
  }

  function resetHourForGame(slug, store) {
    var rule = RESET_RULES[slug];
    if (!rule) return 5;
    if (rule.mode === "kst") return rule.serverHour;
    var region = store && typeof store.region === "string" &&
      Object.prototype.hasOwnProperty.call(SERVER_REGIONS, store.region)
      ? store.region : "asia";
    return (rule.serverHour + (9 - SERVER_REGIONS[region]) + 24) % 24;
  }

  function todayText(date) {
    var p = kstParts(date);
    return p.y + "-" + p.m + "-" + p.d;
  }

  /* "YYYY-MM-DDTHH:MM"(KST) 형식의 정확한 만료 시각만 Date 로 읽습니다. 날짜만 있으면 null. */
  function parseExact(str) {
    if (!str) return null;
    var s = String(str).trim();
    if (!/T\d{2}:\d{2}/.test(s)) return null;
    var hasSec = /T\d{2}:\d{2}:\d{2}/.test(s);
    var hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(s);
    var d = new Date(s + (hasSec ? "" : ":00") + (hasZone ? "" : "+09:00"));
    return isNaN(d.getTime()) ? null : d;
  }

  function normalizeCodeEntry(entry) {
    if (!entry) return null;
    if (Array.isArray(entry)) {
      return {
        g: String(entry[0] || "").trim(),
        slug: String(entry[1] || entry[0] || "").trim(),
        code: String(entry[2] || "").trim(),
        ends: entry.length > 3 && entry[3] !== null && entry[3] !== undefined ? String(entry[3]).trim() : "",
        s: entry.length > 4 && entry[4] !== null && entry[4] !== undefined ? String(entry[4]).trim() : "",
        verify: entry.length > 5 ? !!entry[5] : false,
        report: ""
      };
    }
    if (isPlainObject(entry)) {
      var ends = entry.expireAt || entry.ends || entry.expireDate || "";
      return {
        g: String(entry.g || "").trim(),
        slug: String(entry.slug || entry.g || "").trim(),
        code: String(entry.code || "").trim(),
        ends: String(ends || "").trim(),
        s: String(entry.s || "").trim(),
        verify: !!entry.verify,
        report: String(entry.report || "").trim(),
        success: entry.success === true
      };
    }
    return null;
  }

  /* nexa-shared-data.js(classifyCodeStatus + expiryInfo)와 동일한 판정 규칙:
     1) s:"dead" 또는 현재 시각 기준 만료(정확 시각 <= now, 날짜만 < KST 오늘) → expired
     2) verify:true → verifying_expiry
     3) s:"official" → official_active (유일한 기본 집계 대상)
     4) s:"reported" + report:"success" → user_reported_success
     5) 상태 누락·기타 → unverified (미확인 제외)
     만료 임박(7일 내): 정확 시각은 0 < diff <= 168시간, 날짜만은 0 <= dday <= 7일. */
  function evaluateCode(rawEntry, nowDate) {
    var code = normalizeCodeEntry(rawEntry);
    var now = nowDate || new Date();
    if (!code || !code.g || !code.code) {
      return { status: "unverified", eligible: false, expired: false, expiringSoon: false, urgency: "" };
    }
    var expired = false;
    var expiringSoon = false;
    var urgency = "";
    var exact = parseExact(code.ends);
    if (exact) {
      var diffMs = exact.getTime() - now.getTime();
      if (diffMs <= 0) {
        expired = true;
      } else {
        var hours = diffMs / 3600000;
        if (hours <= 48) { urgency = "urgent"; expiringSoon = true; }
        else if (hours <= 168) { urgency = "soon"; expiringSoon = true; }
      }
    } else if (code.ends && /^\d{4}-\d{2}-\d{2}$/.test(code.ends.slice(0, 10))) {
      var bits = code.ends.slice(0, 10).split("-");
      var dd = Math.round((dayNumOf(bits[0], bits[1], bits[2]) - todayNum(now)) / 86400000);
      if (dd < 0) {
        expired = true;
      } else if (dd <= 2) {
        urgency = "urgent";
        expiringSoon = true;
      } else if (dd <= 7) {
        urgency = "soon";
        expiringSoon = true;
      }
    }

    var status;
    if (code.s === "dead" || expired) status = "expired";
    else if (code.verify) status = "verifying_expiry";
    else if (code.s === "official") status = "official_active";
    else if (code.s === "reported" && (code.report === "success" || code.success)) status = "user_reported_success";
    else status = "unverified";

    var eligible = status === "official_active";
    return {
      code: code,
      status: status,
      eligible: eligible,
      expired: status === "expired",
      expiringSoon: eligible && expiringSoon,
      urgency: eligible ? urgency : ""
    };
  }

  function classifyCode(rawEntry, nowDate) {
    return evaluateCode(rawEntry, nowDate).status;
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
      if (!missing && tile.removeAttribute && tile.title === missingText) tile.removeAttribute("title");
      if (missing && missingText && tile.setAttribute) tile.setAttribute("title", missingText);
    }
  }

  /* MY NEXA loadTasks()+rollPeriods()와 동일한 기간 판정(저장값은 수정하지 않음):
     - v2: 게임별 dayKeys[slug]/weekKeys[slug]를 해당 게임의 서버 초기화 시각(resetHourForGame)으로 판정
     - v1: dayKeys/weekKeys가 비어 있으면 MY 이관 규칙처럼 dailyKey/weeklyKey를 각 게임에 적용해
           동일한 서버 초기화 시각(아시아 실버 팰리스 05:00 KST, LoL/TFT 00:00 KST 등)으로 판정 */
  function taskPeriodMatches(slug, store, now) {
    var dayKeys = isPlainObject(store.dayKeys) ? store.dayKeys : null;
    var weekKeys = isPlainObject(store.weekKeys) ? store.weekKeys : null;
    var hasDayKeys = !!(dayKeys && Object.keys(dayKeys).length);
    var hasWeekKeys = !!(weekKeys && Object.keys(weekKeys).length);

    var hour = resetHourForGame(slug, store);
    var curDay = periodDay(hour, now);
    var curWeek = periodWeek(curDay);

    var dailyActive = false;
    if (dayKeys && typeof dayKeys[slug] === "string" && dayKeys[slug]) {
      dailyActive = dayKeys[slug] === curDay;
    } else if (!hasDayKeys && typeof store.dailyKey === "string" && store.dailyKey) {
      dailyActive = store.dailyKey === curDay;
    }

    var weeklyActive = false;
    if (weekKeys && typeof weekKeys[slug] === "string" && weekKeys[slug]) {
      weeklyActive = weekKeys[slug] === curWeek;
    } else if (!hasWeekKeys && typeof store.weeklyKey === "string" && store.weeklyKey) {
      weeklyActive = store.weeklyKey === curWeek;
    }

    return { daily: dailyActive, weekly: weeklyActive };
  }

  function apply(nowDate) {
    var data = payload();
    if (!data) return;
    var now = nowDate || new Date();
    var today = data.date || todayText(now);
    var favs = favourites();
    var scope = favs.length ? favs.map(function (item) { return String(item.slug); }) : null;

    var codeLink = document.querySelector('[data-today-tile="codes"]');
    if (codeLink && codeLink.getAttribute && codeLink.setAttribute) {
      var base = (codeLink.getAttribute("href") || "").split("#")[0];
      if (base) codeLink.setAttribute("href", base + (scope ? "#today-favs" : "#today-all"));
    }
    /* 047-B: 임박 마감 pill도 코드 타일과 같은 범위 해시로 바로 들어가게 맞춥니다. */
    var expLink = document.querySelector("[data-today-expiring]");
    if (expLink && expLink.getAttribute && expLink.setAttribute) {
      var expBase = (expLink.getAttribute("href") || "").split("#")[0];
      if (expBase) expLink.setAttribute("href", expBase + (scope ? "#today-favs" : "#today-all"));
    }

    function inScope(slug) {
      if (!scope) return true;
      return scope.indexOf(String(slug)) >= 0;
    }

    /* --- 1) 미사용 공식 확인 코드 + 7일 내 만료 임박 (현재 시각 기준 실시간 재판정) --- */
    var expiringSoon = 0;
    if (data.codes !== null && data.codes !== undefined) {
      var rawUsed = read(USED_KEY, {});
      var used = isPlainObject(rawUsed) ? rawUsed : {};
      var codes = 0, covered = !scope || data.codes.length === 0;
      for (var i = 0; i < data.codes.length; i += 1) {
        var ev = evaluateCode(data.codes[i], now);
        if (ev.code && inScope(ev.code.slug)) covered = true;
        if (!ev.eligible || !ev.code) continue;
        if (!inScope(ev.code.slug)) continue;
        if (used[ev.code.g + ":" + ev.code.code]) continue;
        codes += 1;
        if (ev.expiringSoon) expiringSoon += 1;
      }
      setValue("codes", codes, !covered);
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

    /* --- 3) 남은 숙제 (MY v2 게임별 dayKeys·weekKeys 및 v1 dailyKey·weeklyKey 호환) --- */
    var card = document.querySelector("[data-today-card]");
    var tasksSetupVal = card && card.getAttribute ? (card.getAttribute("data-label-tasks-setup") || "") : "";
    var tasksSetupLabel = card && card.getAttribute ? (card.getAttribute("data-label-tasks-setup-label") || "") : "";
    var tasksDefaultLabel = card && card.getAttribute ? (card.getAttribute("data-label-tasks-default") || "") : "";

    function setTaskLabelText(text) {
      if (!text) return;
      var lbl = document.querySelector('[data-today-label="tasks"]');
      if (!lbl) return;
      if (lbl.childNodes && lbl.childNodes.length && lbl.childNodes[0].nodeType === 3) {
        lbl.childNodes[0].nodeValue = text;
      } else {
        lbl.textContent = text;
      }
    }

    if (data.tasks !== null && data.tasks !== undefined) {
      var stored = read(TASKS_KEY, null);
      var store = isPlainObject(stored) ? stored : {};
      var dailyDone = isPlainObject(store.dailyDone) ? store.dailyDone : {};
      var weeklyDone = isPlainObject(store.weeklyDone) ? store.weeklyDone : {};

      /* 즐겨찾기('내 게임')가 있으면 관심 게임 기준으로 집계하고, 없으면 MY에서 켠 게임 확인 */
      var games = [];
      var hasEnabled = false;
      var hasGamesMap = false;
      if (scope) {
        for (var s = 0; s < scope.length; s += 1) {
          if (data.tasks[scope[s]] && games.indexOf(scope[s]) < 0) games.push(scope[s]);
        }
      } else {
        var enabled = isPlainObject(store.games) ? store.games : null;
        if (enabled && Object.keys(enabled).length) {
          hasGamesMap = true;
          for (var slug in enabled) {
            if (Object.prototype.hasOwnProperty.call(enabled, slug) && enabled[slug] && data.tasks[slug]) {
              games.push(slug);
              hasEnabled = true;
            }
          }
        }
      }

      function isSameGameSet(listA, listB) {
        var a = Array.isArray(listA) ? listA : [];
        var b = Array.isArray(listB) ? listB : [];
        var mapA = {};
        var mapB = {};
        var countA = 0;
        var countB = 0;
        for (var i = 0; i < a.length; i += 1) {
          if (a[i] && !mapA[a[i]]) { mapA[a[i]] = true; countA += 1; }
        }
        for (var j = 0; j < b.length; j += 1) {
          if (b[j] && !mapB[b[j]]) { mapB[b[j]] = true; countB += 1; }
        }
        if (countA !== countB) return false;
        for (var k in mapA) {
          if (Object.prototype.hasOwnProperty.call(mapA, k) && !mapB[k]) return false;
        }
        return true;
      }

      var hasAnyDone = !!(
        Object.keys(dailyDone).some(function (k) { return !!dailyDone[k]; }) ||
        Object.keys(weeklyDone).some(function (k) { return !!weeklyDone[k]; })
      );
      var isDefaultRegion = !store.region || store.region === "asia";
      var isPassiveAutoInit = store.autoInit === true && !hasAnyDone;
      /* 구버전 /my/ 단순 방문으로 자동 저장된 기본값(기본 4게임·아시아·완료 0건·userConfigured 없음)도
         관심 게임 미설정 상태에서는 개인 숙제 33건으로 노출하지 않고 설정 유도를 유지합니다. */
      var isLegacyDefaultOnly = store.userConfigured !== true && !hasAnyDone && isDefaultRegion &&
        (!hasEnabled || isSameGameSet(games, data.taskDefault || []));

      var isUnsetNewVisitor = !scope && (isPassiveAutoInit || isLegacyDefaultOnly) && !!tasksSetupVal;
      var tasksEl = document.querySelector('[data-today-value="tasks"]');
      var tasksTile = tasksEl && tasksEl.closest ? tasksEl.closest("[data-today-tile]") : null;

      if (isUnsetNewVisitor) {
        if (tasksEl) tasksEl.textContent = tasksSetupVal;
        if (tasksTile) {
          if (tasksTile.removeAttribute && card && card.getAttribute &&
              tasksTile.title === card.getAttribute("data-label-missing")) tasksTile.removeAttribute("title");
          if (tasksTile.setAttribute) tasksTile.setAttribute("data-today-state", "setup");
          tasksTile.className = String(tasksTile.className || "")
            .replace(/\s*is-empty/g, "").replace(/\s*is-missing/g, "").replace(/\s*is-setup/g, "") + " is-setup";
        }
        setTaskLabelText(tasksSetupLabel);
      } else {
        /* 게임 설정 맵(store.games)이 없는 구형 v1 완료 기록만 기본 게임 목록으로 폴백합니다.
           MY에서 사용자가 게임을 명시적으로 전부 끈 경우(hasGamesMap && !games.length)는 0건으로 유지합니다. */
        if (!scope && !hasGamesMap && !games.length) games = data.taskDefault || [];
        var left = 0;
        for (var g = 0; g < games.length; g += 1) {
          var gSlug = games[g];
          var catalog = data.tasks[gSlug];
          if (!catalog) continue;
          var match = taskPeriodMatches(gSlug, store, now);
          var daily = Array.isArray(catalog.d) ? catalog.d : [];
          var weekly = Array.isArray(catalog.w) ? catalog.w : [];
          for (var d = 0; d < daily.length; d += 1) {
            if (!(match.daily && dailyDone[gSlug + ":" + daily[d]])) left += 1;
          }
          for (var w = 0; w < weekly.length; w += 1) {
            if (!(match.weekly && weeklyDone[gSlug + ":" + weekly[w]])) left += 1;
          }
        }
        if (tasksTile) {
          tasksTile.className = String(tasksTile.className || "").replace(/\s*is-setup/g, "");
        }
        setTaskLabelText(tasksDefaultLabel);
        // A populated catalog with no matching favorite is not a completed checklist.
        var unsupported = !!scope && !games.length && Object.keys(data.tasks).length > 0;
        setValue("tasks", left, unsupported);
      }
    } else {
      setValue("tasks", 0, true);
    }

    /* --- 4) 신규 소식 --- */
    var newsVal = null;
    if (data.news !== null && data.news !== undefined) {
      var news = 0;
      for (var k = 0; k < data.news.length; k += 1) {
        var item = data.news[k] || [];
        if (!inScope(item[0])) continue;
        if (String(item[1] || "").slice(0, 10) === today) news += 1;
      }
      newsVal = news;
      setValue("news", news, false);
    } else {
      setValue("news", 0, true);
    }

    /* --- 기준 표시 + 확인 가능한 만료 임박/진행 중 이벤트 보조 칩 --- */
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

    /* --- 히어로 MY NEXA 바로가기 개인화 상태 동기화 --- */
    var myHeroEl = document.querySelector('[data-hero-stat="my"]');
    var myHeroLink = myHeroEl && myHeroEl.closest ? myHeroEl.closest('[data-hero-shortcut="my"]') : null;
    if (myHeroEl && myHeroEl.getAttribute) {
      var myMine = myHeroEl.getAttribute("data-label-mine") || "{n}";
      var myNew = myHeroEl.getAttribute("data-label-new") || "";
      if (scope && scope.length) {
        myHeroEl.textContent = myMine.replace("{n}", String(scope.length));
        if (myHeroLink && myHeroLink.setAttribute) myHeroLink.setAttribute("data-hero-my-unset", "false");
      } else if (myNew) {
        myHeroEl.textContent = myNew;
        if (myHeroLink && myHeroLink.setAttribute) myHeroLink.setAttribute("data-hero-my-unset", "true");
      }
    }
  }

  apply();

  /* 신규 방문자가 '설정' 상태의 숙제 타일 또는 미설정 MY NEXA 바로가기를 누르면 관심 게임 설정 영역을 바로 엽니다. */
  function openOnboardPicker(event) {
    var onboard = document.querySelector("[data-onboard]");
    if (!onboard) return false;
    var trigger = onboard.hidden
      ? document.querySelector("[data-onboard-open]")
      : (document.querySelector("[data-onboard-expand]") || document.querySelector("[data-onboard-open]"));
    if (!trigger || typeof trigger.click !== "function") return false;
    event.preventDefault();
    trigger.click();
    if (typeof onboard.scrollIntoView === "function") {
      onboard.scrollIntoView({ behavior: "smooth", block: "center" });
    }
    return true;
  }

  function onDocClick(event) {
    var t = event && event.target;
    if (!t || !t.closest) return;
    if (t.closest('[data-today-tile="tasks"][data-today-state="setup"]')) {
      openOnboardPicker(event);
      return;
    }
    if (t.closest('[data-hero-shortcut="my"][data-hero-my-unset="true"]')) {
      openOnboardPicker(event);
    }
  }

  /* 즐겨찾기·사용 표시·숙제 변경 및 탭 복귀(storage · visibilitychange · pageshow) 시 다시 셉니다. */
  function onChange(event) {
    if (event && event.key && event.key !== FAV_KEY && event.key !== USED_KEY && event.key !== TASKS_KEY) return;
    apply();
  }
  function onVisible() {
    if (document && document.hidden) return;
    apply();
  }
  try {
    if (window && typeof window.addEventListener === "function") {
      window.addEventListener("storage", onChange);
      window.addEventListener("nexa:favs", function () { apply(); });
      window.addEventListener("pageshow", function () { apply(); });
    }
  } catch (error) {}
  try {
    if (document && typeof document.addEventListener === "function") {
      document.addEventListener("nexa:today", function () { apply(); });
      document.addEventListener("visibilitychange", onVisible);
      document.addEventListener("click", onDocClick);
    }
  } catch (error) {}

  /* 072-E: 홈을 열어 둔 채 코드 만료 경계를 넘으면 그 자리에서 다시 셉니다. */
  var boundaryTimer = null;
  function nextCodeBoundaryMs(nowDate) {
    var data = payload();
    if (!data || !Array.isArray(data.codes)) return null;
    var now = (nowDate || new Date()).getTime();
    var next = null;
    data.codes.forEach(function (entry) {
      var code = normalizeCodeEntry(entry);
      if (!code) return;
      var exact = parseExact(code.ends);
      if (!exact) return;
      var t = exact.getTime();
      if (t > now && (next === null || t < next)) next = t;
    });
    return next;
  }
  function scheduleBoundary() {
    if (typeof setTimeout !== "function") return null;
    if (boundaryTimer && typeof clearTimeout === "function") clearTimeout(boundaryTimer);
    var next = nextCodeBoundaryMs();
    if (next === null) return null;
    boundaryTimer = setTimeout(function () {
      apply();
      scheduleBoundary();
    }, Math.min(next - Date.now() + 50, 2147483647));
    return next;
  }
  scheduleBoundary();

  window.__NEXATODAY__ = {
    apply: apply,
    nextCodeBoundaryMs: nextCodeBoundaryMs,
    scheduleBoundary: scheduleBoundary,
    periodDay: periodDay,
    periodWeek: periodWeek,
    resetHourForGame: resetHourForGame,
    evaluateCode: evaluateCode,
    classifyCode: classifyCode
  };
})();
