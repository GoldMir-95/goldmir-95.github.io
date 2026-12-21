/* NEXA 탭 간 실시간 동기화 — localStorage 변경을 감지해 콜백을 즉시 실행합니다.
 *
 * - window 'storage' 이벤트: 다른 탭에서 바뀐 같은 키를 즉시 받습니다.
 * - document 'visibilitychange' / window 'focus' / 'pageshow': 탭으로 돌아왔을 때
 *   그동안 놓친 변경을 스냅샷 비교로 따라잡습니다.
 * - 저장소에 쓰지는 않습니다. 읽기와 알림만 담당합니다.
 *
 * 사용:
 *   var off = NexaSync.on(["nexa:favs:v1", "nexa:cal:games"], function (change) { ... });
 *   NexaSync.onAny(function (change) { ... });
 */
(function (global) {
  "use strict";
  if (global.NexaSync) return;

  /* 감시하는 키. 브리프의 별칭(nexa:codes:used:v1, nexa:tasks:done:v1)도 함께 받아 줍니다. */
  var WATCHED = [
    "nexa:favs:v1",
    "nexa:codes:used",
    "nexa:my:tasks:v1",
    "nexa:sp:roster:v1",
    "nexa:sp:party:v1",
    "nexa:sp:squad2:v1",
    "nexa:cal:games",
    "nexa:visited:v1",
    "nexa:my:party:note:v1",
    "nexa:feed:read:v1",
    "nexa:my:today-done:v1"
  ];

  /* 별칭 → 실제 저장 키 */
  var ALIASES = {
    "nexa:codes:used:v1": "nexa:codes:used",
    "nexa:tasks:done:v1": "nexa:my:tasks:v1"
  };

  function canonical(key) {
    if (!key) return "";
    return ALIASES[key] || String(key);
  }

  var storage = null;
  try {
    storage = global.localStorage;
  } catch (e) {
    /* 사생활 보호 모드 등에서 접근만으로 예외가 날 수 있습니다. */
    storage = null;
  }
  var supported = !!storage;

  var lastValues = {};
  function readKey(key) {
    try {
      if (!storage) return null;
      var v = storage.getItem(key);
      return v === undefined ? null : v;
    } catch (e) { return null; }
  }
  function initSnapshot() {
    for (var i = 0; i < WATCHED.length; i++) lastValues[WATCHED[i]] = readKey(WATCHED[i]);
  }
  initSnapshot();

  var registrations = []; /* { keys: {canonical: true}, fn: function } */

  function isWatched(key) {
    return WATCHED.indexOf(key) !== -1;
  }

  function notify(key, detail) {
    var list = registrations.slice();
    for (var i = 0; i < list.length; i++) {
      var reg = list[i];
      if (!reg) continue;
      if (reg.keys && !reg.keys[key]) continue;
      try {
        reg.fn({
          key: key,
          canonicalKey: key,
          rawKey: detail && detail.rawKey ? detail.rawKey : key,
          newValue: detail ? detail.newValue : null,
          oldValue: detail ? detail.oldValue : null,
          source: detail && detail.source ? detail.source : "storage"
        });
      } catch (e) {
        /* 한 콜백의 오류가 다른 콜백이나 페이지 동작을 막지 않도록 */
        if (global.console && global.console.error) global.console.error("[NexaSync] callback error", e);
      }
    }
    try {
      if (typeof global.CustomEvent === "function" && global.dispatchEvent) {
        global.dispatchEvent(new global.CustomEvent("nexasync:change", {
          detail: {
            key: key,
            canonicalKey: key,
            newValue: detail ? detail.newValue : null,
            source: detail && detail.source ? detail.source : "storage"
          }
        }));
      }
    } catch (e) { /* CustomEvent 미지원 환경 */ }
  }

  function handleStorageEvent(event) {
    if (!event) return;
    if (event.storageArea && event.storageArea !== storage) return;
    if (event.key === null) {
      /* localStorage.clear() — 감시 중인 모든 키를 알립니다. */
      for (var i = 0; i < WATCHED.length; i++) {
        var k = WATCHED[i];
        var prev = lastValues[k] === undefined ? null : lastValues[k];
        lastValues[k] = null;
        if (prev !== null) {
          notify(k, { rawKey: null, newValue: null, oldValue: prev, source: "storage" });
        }
      }
      return;
    }
    var ck = canonical(event.key);
    if (!isWatched(ck)) return;
    var oldValue = lastValues[ck] === undefined ? event.oldValue : lastValues[ck];
    lastValues[ck] = event.newValue === undefined ? null : event.newValue;
    if (oldValue === lastValues[ck]) return;
    notify(ck, {
      rawKey: event.key,
      newValue: lastValues[ck],
      oldValue: oldValue === undefined ? null : oldValue,
      source: "storage"
    });
  }

  /* 탭으로 돌아왔을 때: 마지막 스냅샷과 현재 저장소를 비교해 바뀐 키만 알립니다. */
  function refresh(source) {
    if (!storage) return [];
    var changed = [];
    for (var i = 0; i < WATCHED.length; i++) {
      var k = WATCHED[i];
      var now = readKey(k);
      var prev = lastValues[k] === undefined ? null : lastValues[k];
      if (now !== prev) {
        lastValues[k] = now;
        changed.push(k);
        notify(k, { rawKey: k, newValue: now, oldValue: prev, source: source || "manual" });
      }
    }
    return changed;
  }

  function normalizeKeys(keys) {
    var map = {};
    if (!keys) return null;
    if (typeof keys === "string") keys = [keys];
    if (keys && typeof keys.length === "number") {
      for (var i = 0; i < keys.length; i++) {
        var k = canonical(keys[i]);
        if (isWatched(k)) map[k] = true;
      }
    }
    if (!keys.length && typeof keys.length !== "number") return null;
    return map;
  }

  /* on(keys, fn) — 지정한 키가 바뀌면 fn(change) 즉시 실행. 해제 함수를 돌려줍니다. */
  function on(keys, fn) {
    if (typeof fn !== "function") return function () {};
    var map = normalizeKeys(keys);
    var reg = { keys: map, fn: fn };
    registrations.push(reg);
    return function off() {
      var idx = registrations.indexOf(reg);
      if (idx > -1) registrations.splice(idx, 1);
    };
  }

  function onAny(fn) {
    if (typeof fn !== "function") return function () {};
    var reg = { keys: null, fn: fn };
    registrations.push(reg);
    return function off() {
      var idx = registrations.indexOf(reg);
      if (idx > -1) registrations.splice(idx, 1);
    };
  }

  function emit(key) {
    var ck = canonical(key);
    if (!isWatched(ck)) return false;
    var v = readKey(ck);
    lastValues[ck] = v;
    notify(ck, { rawKey: key, newValue: v, oldValue: null, source: "manual" });
    return true;
  }

  if (global.addEventListener) {
    global.addEventListener("storage", handleStorageEvent);
    global.addEventListener("focus", function () { refresh("focus"); });
    global.addEventListener("pageshow", function () { refresh("pageshow"); });
  }
  if (typeof document !== "undefined" && document.addEventListener) {
    document.addEventListener("visibilitychange", function () {
      if (document.visibilityState === "visible") refresh("visibilitychange");
    });
  }

  global.NexaSync = {
    version: "1.0.0",
    supported: supported,
    keys: WATCHED.slice(0),
    aliases: ALIASES,
    canonical: canonical,
    isWatched: function (key) { return isWatched(canonical(key)); },
    on: on,
    onAny: onAny,
    emit: emit,
    refresh: refresh,
    get: function (key) { return readKey(canonical(key)); },
    snapshot: function () {
      var out = {};
      for (var i = 0; i < WATCHED.length; i++) out[WATCHED[i]] = readKey(WATCHED[i]);
      return out;
    }
  };
})(typeof window !== "undefined" ? window : this);
