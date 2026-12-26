/*!
 * NEXA SSOT Metrics & Canonical Slug Contract (Phase 1 / Sprint 1)
 *
 * Single pure calculation layer shared across Home, /codes/, /calendar/, /my/, /feed/,
 * and CI verification. Handles canonical slug normalization ("silver" <-> "silver-palace"),
 * non-looping locale resolution, consistent KST event windows, and metric-labeled code counts.
 */
(function (root) {
  "use strict";

  var DEFAULT_ALIASES = {
    "silver": "silver-palace"
  };
  var DEFAULT_CODE_KEYS = {
    "silver-palace": "silver",
    "genshin": "genshin",
    "wuwa": "wuwa",
    "starrail": "starrail",
    "pokemon": "pokemon"
  };
  var DEFAULT_CAL_KEYS = {
    "silver-palace": "silver",
    "genshin": "genshin",
    "wuwa": "wuwa",
    "starrail": "starrail",
    "pokemon": "pokemon",
    "tft": "tft",
    "lol": "lol",
    "ananta": "ananta"
  };
  var SHARED_STORAGE_FALLBACKS = {
    "nexa:codes:used": ["nexa:codes:used", "nexa:codes:used:v1"],
    "nexa:my:tasks:v1": ["nexa:my:tasks:v1", "nexa:tasks:done:v1"],
    "nexa:favs:v1": ["nexa:favs:v1"],
    "nexa:cal:games": ["nexa:cal:games"]
  };

  function resolveGameSlug(raw, gamesList) {
    var s = String(raw == null ? "" : raw).trim();
    if (!s) return "";
    if (Array.isArray(gamesList)) {
      for (var i = 0; i < gamesList.length; i++) {
        var g = gamesList[i];
        if (!g) continue;
        if (g.id === s) return g.id;
        var al = g.legacy_aliases || {};
        if (al.cal_key === s || al.code_key === s) return g.id;
      }
    }
    return DEFAULT_ALIASES[s] || s;
  }

  function toCodeKey(raw, gamesList) {
    var canon = resolveGameSlug(raw, gamesList);
    if (Array.isArray(gamesList)) {
      for (var i = 0; i < gamesList.length; i++) {
        var g = gamesList[i];
        if (g && g.id === canon && g.legacy_aliases && g.legacy_aliases.code_key) {
          return g.legacy_aliases.code_key;
        }
      }
    }
    return DEFAULT_CODE_KEYS[canon] || canon;
  }

  function toCalKey(raw, gamesList) {
    var canon = resolveGameSlug(raw, gamesList);
    if (Array.isArray(gamesList)) {
      for (var i = 0; i < gamesList.length; i++) {
        var g = gamesList[i];
        if (g && g.id === canon && g.legacy_aliases && g.legacy_aliases.cal_key) {
          return g.legacy_aliases.cal_key;
        }
      }
    }
    return DEFAULT_CAL_KEYS[canon] || canon;
  }

  function resolveCanonicalLocale(entity, defaultLanguage) {
    var avail = entity && Array.isArray(entity.available_locales) ? entity.available_locales : ["ko"];
    var defLang = defaultLanguage || "en";
    if (avail.indexOf(defLang) !== -1) return defLang;
    return avail[0] || "ko";
  }

  function parseKstTimestamp(isoOrDate, endOfDay) {
    if (!isoOrDate || typeof isoOrDate !== "string") return null;
    var s = isoOrDate.trim();
    if (!s) return null;
    if (/^\d{4}-\d{2}-\d{2}$/.test(s)) {
      /* 날짜만 있는 값은 KST 그날의 마지막 밀리초까지 유효합니다. */
      return Date.parse(s + (endOfDay ? "T23:59:59.999+09:00" : "T00:00:00+09:00"));
    }
    if (s.indexOf("T") !== -1 && !/[Z+-]\d{2}:?\d{2}$/.test(s)) {
      s = s + (s.length === 16 ? ":00+09:00" : "+09:00");
    }
    var ms = Date.parse(s);
    return isFinite(ms) ? ms : null;
  }

  function countGames(games, tools) {
    var gList = Array.isArray(games) ? games : [];
    var tList = Array.isArray(tools) ? tools : [];
    var live = 0, upcoming = 0, archived = 0;
    for (var i = 0; i < gList.length; i++) {
      var st = gList[i] && gList[i].status;
      if (st === "live") live++;
      else if (st === "upcoming") upcoming++;
      else archived++;
    }
    return {
      total_games: gList.length,
      live_games: live,
      upcoming_games: upcoming,
      archived_games: archived,
      total_tools: tList.length,
      total_catalog: gList.length + tList.length
    };
  }

  function normalizeScope(scope, gamesList) {
    if (!scope || scope === "all") return null;
    var arr = Array.isArray(scope) ? scope : [scope];
    var set = {};
    var hasAny = false;
    for (var i = 0; i < arr.length; i++) {
      var c = resolveGameSlug(arr[i], gamesList);
      if (c) { set[c] = true; hasAny = true; }
    }
    return hasAny ? set : {};
  }

  function countUpcomingEvents(events, nowDate, opts) {
    var list = Array.isArray(events) ? events : [];
    var o = opts || {};
    var nowMs = (nowDate instanceof Date ? nowDate : new Date(nowDate || Date.now())).getTime();
    var days = typeof o.days === "number" ? o.days : 7;
    var horizonMs = nowMs + days * 86400000;
    var scopeSet = normalizeScope(o.scope, o.games);
    var matched = [];

    for (var i = 0; i < list.length; i++) {
      var ev = list[i];
      if (!ev || ev.status === "ended" || ev.status === "cancelled") continue;
      var canon = resolveGameSlug(ev.game_id, o.games);
      if (scopeSet && !scopeSet[canon]) continue;
      var endMs = parseKstTimestamp(ev.ends_at || ev.starts_at, ev.time_precision === "date_only");
      var startMs = parseKstTimestamp(ev.starts_at, false);
      if (endMs === null || startMs === null) continue;
      if (endMs < nowMs) continue;
      if (startMs <= horizonMs) matched.push(ev);
    }

    return {
      metric_id: "events_upcoming_" + days + "d",
      days: days,
      count: matched.length,
      items: matched
    };
  }

  function isCodeUsed(codeObj, usedMap, gamesList) {
    if (!usedMap || typeof usedMap !== "object") return false;
    if (usedMap[codeObj.id] === true) return true;
    var canon = resolveGameSlug(codeObj.game_id, gamesList);
    var codeKey = codeObj.code_key || toCodeKey(canon, gamesList);
    if (usedMap[codeKey + ":" + codeObj.code] === true) return true;
    if (usedMap[canon + ":" + codeObj.code] === true) return true;
    return false;
  }

  /* opts.reported — 브라우저 로컬 ‘만료됨’ 제보 맵(nexa:codes:reportedExpired와 같은 <game>:<CODE> 키 형식).
     원본 레코드와 used 기록은 바꾸지 않고, 제보된 코드를 로컬 만료처럼 취급합니다.
     키는 legacy code_key("silver:CODE")와 canonical slug("silver-palace:CODE") 모두 인식합니다. */
  function isCodeReported(codeObj, reportedMap, gamesList) {
    if (!reportedMap || typeof reportedMap !== "object") return false;
    if (reportedMap[codeObj.id] === true) return true;
    var canon = resolveGameSlug(codeObj.game_id, gamesList);
    var codeKey = codeObj.code_key || toCodeKey(canon, gamesList);
    if (reportedMap[codeKey + ":" + codeObj.code] === true) return true;
    if (reportedMap[canon + ":" + codeObj.code] === true) return true;
    return false;
  }

  function summarizeCodes(codes, usedMap, nowDate, opts) {
    var list = Array.isArray(codes) ? codes : [];
    var o = opts || {};
    var reportedMap = o.reported || null;
    var nowMs = (nowDate instanceof Date ? nowDate : new Date(nowDate || Date.now())).getTime();
    var sevenDaysMs = nowMs + 7 * 86400000;
    var scopeSet = normalizeScope(o.scope, o.games);

    var activeAll = 0, officialTotal = 0, officialUnused = 0, expiring7d = 0, expired = 0;
    for (var i = 0; i < list.length; i++) {
      var c = list[i];
      if (!c) continue;
      var canon = resolveGameSlug(c.game_id, o.games);
      if (scopeSet && !scopeSet[canon]) continue;
      var expiresRaw = c.expires_at ? String(c.expires_at).trim() : "";
      var isDateOnly = c.expiry_precision === "date_only" || /^\d{4}-\d{2}-\d{2}$/.test(expiresRaw);
      var expMs = expiresRaw ? parseKstTimestamp(expiresRaw, isDateOnly) : null;
      /* 정확한 시각이 있는 쿠폰은 그 시각부터 만료(<=, 기존 nexa-shared-data.js isExpired의 diffMs <= 0과 동일).
         날짜만 있는 쿠폰은 KST 그날의 마지막 밀리초(23:59:59.999)까지 유효하고 다음 날 00:00부터 만료입니다. */
      var isPast = expMs !== null && (isDateOnly ? expMs < nowMs : expMs <= nowMs);
      /* 로컬 만료 제보는 사용 기록과 별개입니다. used와 reported가 동시에 true여도 이 루프에서 한 번만 처리해
         active_all·official_unused 모두 1건만 빠집니다. reported를 지워도 used는 그대로 남습니다. */
      var isReported = isCodeReported(c, reportedMap, o.games);
      if (c.status === "expired" || isPast || isReported) {
        expired++;
        continue;
      }
      activeAll++;
      if (c.status === "official_active") {
        officialTotal++;
        if (!isCodeUsed(c, usedMap, o.games)) {
          officialUnused++;
          if (expMs !== null && expMs <= sevenDaysMs) expiring7d++;
        }
      }
    }

    return {
      active_all: activeAll,
      official_total: officialTotal,
      official_unused: officialUnused,
      expiring_7d: expiring7d,
      expired: expired,
      metric_ids: {
        active_all: "codes_active_all",
        official_unused: "codes_official_unused"
      }
    };
  }

  function readSharedStorageFallback(storage, key) {
    if (!storage || typeof storage.getItem !== "function") return null;
    var candidates = SHARED_STORAGE_FALLBACKS[key] || [key];
    for (var i = 0; i < candidates.length; i++) {
      try {
        var raw = storage.getItem(candidates[i]);
        if (raw != null && raw !== "") return JSON.parse(raw);
      } catch (e) { /* corrupted JSON safely skipped */ }
    }
    return null;
  }

  root.NEXA_METRICS = {
    version: "1.0.0",
    resolveGameSlug: resolveGameSlug,
    toCodeKey: toCodeKey,
    toCalKey: toCalKey,
    resolveCanonicalLocale: resolveCanonicalLocale,
    parseKstTimestamp: parseKstTimestamp,
    countGames: countGames,
    countUpcomingEvents: countUpcomingEvents,
    isCodeUsed: isCodeUsed,
    summarizeCodes: summarizeCodes,
    readSharedStorageFallback: readSharedStorageFallback
  };
})(typeof window !== "undefined" ? window : globalThis);
