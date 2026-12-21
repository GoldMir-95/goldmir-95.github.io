/* NEXA 061-D — 커뮤니티/같이하기 수요 실험 로컬 카운터 (의존성 없음)
   --------------------------------------------------------------------------
   · 세는 것: 진입점 노출(impression) · 클릭(click) · 강한 의향(intent) · 닫기(dismiss)
   · 남기는 곳: 이 브라우저의 localStorage 한 곳뿐입니다. 네트워크로 나가는 코드는 없습니다.
   · 자유 텍스트·링크·사용자 식별자는 받지 않습니다. 허용 목록 값만 셉니다.
   · ARC Raiders / LoL / TFT 는 피클 파일럿 담당이라 이 카운터에서 제외합니다(중복 집계 방지).
   · 기존 분석 끄기(nexa:analytics:optout)와 DNT/GPC 를 존중합니다.
   · 진입점 UI 자체는 만들지 않습니다. 아래 마크업 계약을 붙인 요소만 자동 집계합니다.
       <button data-community-demand="intent"
               data-cd-game="maplestory" data-cd-surface="hub"
               data-cd-variant="a">…</button>
       <section data-community-demand="impression" data-cd-game="any"
                data-cd-surface="home" data-cd-variant="a">…</section>
   · 직접 남길 때: window.NEXA_COMMUNITY_DEMAND.record("click",
       { game: "pokemon", surface: "hub", variant: "a", lang: "ko" })
   · 읽기/지우기: .summary() · .read() · .clear() · .setEnabled(false)
   설계·판정 기준: docs/community-demand-experiment-061d.md */
(function () {
  "use strict";

  var KEY = "nexa:community-demand:v1";
  var OPT_OUT_KEY = "nexa:community-demand:optout";
  var ANALYTICS_OPT_OUT_KEY = "nexa:analytics:optout";
  var EXPERIMENT = "community-demand-061d";
  var MAX_EVENTS = 80;
  var MAX_DAYS = 62;

  /* 피클 담당(arc-raiders·lol·tft)은 의도적으로 빠져 있습니다. */
  var GAMES = {
    any: 1, pokemon: 1, maplestory: 1, wuwa: 1, genshin: 1,
    starrail: 1, sts2: 1, "silver-palace": 1
  };
  var SURFACES = { home: 1, hub: 1, my: 1, feed: 1, search: 1 };
  var VARIANTS = { a: 1, b: 1 };
  var EVENTS = { impression: 1, click: 1, intent: 1, dismiss: 1 };
  var LANGS = { ko: 1, en: 1, "zh-hant": 1 };

  var storage = null;
  try { storage = window.localStorage; } catch (error) { storage = null; }

  function readRaw(key) {
    if (!storage) return null;
    try { return storage.getItem(key); } catch (error) { return null; }
  }
  function writeRaw(key, value) {
    if (!storage) return false;
    try { storage.setItem(key, value); return true; } catch (error) { return false; }
  }
  function removeRaw(key) {
    if (!storage) return;
    try { storage.removeItem(key); } catch (error) {}
  }
  function privacyOptOut() {
    try {
      var nav = window.navigator || {};
      return nav.doNotTrack === "1" || window.doNotTrack === "1" ||
        nav.globalPrivacyControl === true;
    } catch (error) { return false; }
  }
  function enabled() {
    return !!storage && readRaw(OPT_OUT_KEY) !== "1" &&
      readRaw(ANALYTICS_OPT_OUT_KEY) !== "1" && !privacyOptOut();
  }

  function blankBucket() {
    return { impression: 0, click: 0, intent: 0, dismiss: 0, last: 0 };
  }
  function blank() {
    return {
      v: 1, experiment: EXPERIMENT, first: 0, last: 0,
      totals: blankBucket(), byGame: {}, bySurface: {}, byVariant: {},
      days: {}, events: []
    };
  }
  function fixBucket(bucket) {
    var base = blankBucket();
    if (!bucket || typeof bucket !== "object") return base;
    for (var key in base) {
      if (typeof bucket[key] !== "number" || !isFinite(bucket[key]) || bucket[key] < 0) {
        bucket[key] = base[key];
      }
    }
    return bucket;
  }
  function load() {
    var raw = readRaw(KEY);
    if (!raw) return blank();
    var data = null;
    try { data = JSON.parse(raw); } catch (error) { data = null; }
    if (!data || typeof data !== "object" || data.v !== 1 ||
        data.experiment !== EXPERIMENT) return blank();
    var base = blank();
    for (var key in base) if (!(key in data)) data[key] = base[key];
    data.totals = fixBucket(data.totals);
    ["byGame", "bySurface", "byVariant", "days"].forEach(function (name) {
      if (!data[name] || typeof data[name] !== "object" || Array.isArray(data[name])) {
        data[name] = {};
      }
    });
    if (!Array.isArray(data.events)) data.events = [];
    return data;
  }
  function save(store) {
    var days = Object.keys(store.days).sort();
    while (days.length > MAX_DAYS) delete store.days[days.shift()];
    if (store.events.length > MAX_EVENTS) store.events = store.events.slice(-MAX_EVENTS);
    return writeRaw(KEY, JSON.stringify(store));
  }

  function pick(value, allowed, fallback) {
    var text = String(value === undefined || value === null ? "" : value)
      .trim().toLowerCase();
    return allowed[text] ? text : fallback;
  }
  function normalize(params) {
    params = params && typeof params === "object" ? params : {};
    return {
      game: pick(params.game, GAMES, ""),
      surface: pick(params.surface, SURFACES, ""),
      variant: pick(params.variant, VARIANTS, "a"),
      lang: pick(params.lang, LANGS, "")
    };
  }
  /* KST 날짜 버킷 — 기기 시간대와 무관하게 실험 일자를 맞춥니다. */
  function kstDay(now) {
    var d = new Date(now + 9 * 60 * 60 * 1000);
    function pad(n) { return (n < 10 ? "0" : "") + n; }
    return d.getUTCFullYear() + "-" + pad(d.getUTCMonth() + 1) + "-" + pad(d.getUTCDate());
  }
  function bump(map, key, event, now) {
    if (!key) return;
    var bucket = fixBucket(map[key]);
    bucket[event] += 1;
    bucket.last = now;
    map[key] = bucket;
  }

  function record(event, params) {
    try {
      var name = pick(event, EVENTS, "");
      var p = normalize(params);
      /* 허용 목록 밖 게임(피클 담당 포함)·표면은 세지 않습니다. */
      if (!name || !p.game || !p.surface || !enabled()) return false;
      var now = Date.now();
      var store = load();
      if (!store.first) store.first = now;
      store.last = now;
      store.totals = fixBucket(store.totals);
      store.totals[name] += 1;
      store.totals.last = now;
      bump(store.byGame, p.game, name, now);
      bump(store.bySurface, p.surface, name, now);
      bump(store.byVariant, p.variant, name, now);
      bump(store.days, kstDay(now), name, now);
      store.events.push({
        e: name, t: now, game: p.game, surface: p.surface,
        variant: p.variant, lang: p.lang
      });
      return save(store);
    } catch (error) { return false; }
  }

  function rate(numerator, denominator) {
    if (!denominator) return null;
    return Math.round((numerator / denominator) * 10000) / 10000;
  }
  function withRates(bucket) {
    var b = fixBucket(bucket);
    return {
      impression: b.impression, click: b.click, intent: b.intent,
      dismiss: b.dismiss, last: b.last,
      ctr: rate(b.click, b.impression),
      intentRate: rate(b.intent, b.impression),
      intentPerClick: rate(b.intent, b.click),
      dismissRate: rate(b.dismiss, b.impression)
    };
  }
  function mapWithRates(map) {
    var out = {};
    Object.keys(map).sort().forEach(function (key) { out[key] = withRates(map[key]); });
    return out;
  }
  function summary() {
    var store = load();
    return {
      experiment: EXPERIMENT,
      enabled: enabled(),
      first: store.first, last: store.last,
      totals: withRates(store.totals),
      byGame: mapWithRates(store.byGame),
      bySurface: mapWithRates(store.bySurface),
      byVariant: mapWithRates(store.byVariant),
      days: mapWithRates(store.days),
      eventCount: store.events.length
    };
  }

  /* ---- 마크업 계약 자동 집계 (UI 를 만들거나 이동을 막지 않음) ---- */
  var seenImpressions = {};
  function paramsOf(el) {
    var lang = "";
    try {
      lang = document.documentElement.getAttribute("lang") || "";
    } catch (error) {}
    return {
      game: el.getAttribute("data-cd-game"),
      surface: el.getAttribute("data-cd-surface"),
      variant: el.getAttribute("data-cd-variant"),
      lang: lang
    };
  }
  function countImpression(el) {
    var p = paramsOf(el);
    var dedupeKey = [p.game, p.surface, p.variant].join("|");
    if (seenImpressions[dedupeKey]) return;
    if (record("impression", p)) seenImpressions[dedupeKey] = true;
  }
  function bind(root) {
    try {
      var scope = root && root.querySelectorAll ? root : document;
      var nodes = scope.querySelectorAll("[data-community-demand]");
      var impressions = [];
      Array.prototype.forEach.call(nodes, function (el) {
        if (el.getAttribute("data-community-demand") === "impression") impressions.push(el);
      });
      if (!impressions.length) return impressions.length;
      if (typeof window.IntersectionObserver === "function") {
        var observer = new window.IntersectionObserver(function (entries) {
          entries.forEach(function (entry) {
            if (entry.isIntersecting) {
              countImpression(entry.target);
              observer.unobserve(entry.target);
            }
          });
        }, { threshold: 0.5 });
        impressions.forEach(function (el) { observer.observe(el); });
      } else {
        impressions.forEach(countImpression);
      }
      return impressions.length;
    } catch (error) { return 0; }
  }

  window.NEXA_COMMUNITY_DEMAND = {
    key: KEY,
    version: 1,
    experiment: EXPERIMENT,
    record: record,
    summary: summary,
    read: load,
    bind: bind,
    enabled: enabled,
    clear: function () { removeRaw(KEY); seenImpressions = {}; return true; },
    setEnabled: function (on) {
      if (on === false) { writeRaw(OPT_OUT_KEY, "1"); removeRaw(KEY); }
      else removeRaw(OPT_OUT_KEY);
      return enabled();
    }
  };

  try {
    document.addEventListener("click", function (event) {
      try {
        var node = event.target;
        var el = node && node.closest ? node.closest("[data-community-demand]") : null;
        if (!el) return;
        var name = el.getAttribute("data-community-demand");
        if (name && name !== "impression") record(name, paramsOf(el));
      } catch (error) {}
    }, true);
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", function () { bind(document); });
    } else {
      bind(document);
    }
  } catch (error) {
    /* 집계는 조용히 포기합니다 — 페이지 동작에 영향을 주지 않습니다. */
  }
})();
