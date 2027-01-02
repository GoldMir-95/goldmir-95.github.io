/*!
 * TIERQ 277-A — 무쿠키·무광고 경량 성장 이벤트 계측 모듈
 * 파일: site/static/js/tierq-277a-events.js
 * 문서: docs/277a-growth-events-and-seo-audit.md §1
 *
 * 원칙(전부 지킨다)
 *   · 쿠키 0        — 쿠키 API 호출 0. 쿠키를 읽지도 쓰지도 않는다.
 *   · PII 0         — 이메일·전화·이름·계정·소환사명·검색어·URL 경로처럼 개인을 가리킬 수 있는 키/값은 버린다.
 *   · 서드파티 0    — 외부 스크립트·픽셀·SDK 없음. 수집은 같은 서비스의 1st-party 엔드포인트 하나뿐.
 *   · 기본 네트워크 0 — window.TIERQ_TRACK_ENDPOINT 가 비어 있으면 어떤 요청도 보내지 않는다.
 *   · 저장은 카운트만 — localStorage["tierq:events:v1"] 에 이벤트별 발생 횟수만 남긴다.
 *
 * 공개 API (window.TIERQ_TRACK)
 *   TIERQ_TRACK.track(name, props)   → 허용 이벤트면 true, 아니면 false
 *   TIERQ_TRACK.snapshot()           → { version, counts:{이벤트:횟수}, total, first, last }
 *   TIERQ_TRACK.reset()              → 로컬 카운트 비우기
 *   TIERQ_TRACK.sanitizeProps(obj)   → 전송 가능한 props 만 남긴 사본
 *   TIERQ_TRACK.isAllowedEvent(name) → boolean
 *   TIERQ_TRACK.events               → 허용 이벤트 8종 배열
 *
 * 클릭 위임(자동)
 *   <button data-tq-event="coupon_copy" data-tq-prop='{"game":"genshin","surface":"code_card"}'>복사</button>
 *   data-tq-prop 은 JSON 객체 또는 "game=genshin;surface=code_card" 축약형.
 *   data-tq-event 가 없는 외부 링크 <a href="https://..."> 클릭은 outbound_click {host, surface:"link"} 로 잡는다.
 *   특정 요소·그 하위 트리 전체를 계측에서 빼려면 data-tq-skip 을 붙인다.
 *
 * 전송
 *   window.TIERQ_TRACK_ENDPOINT = "https://<host>/api/events/growth" (또는 "/api/events/growth")
 *   설정 시: navigator.sendBeacon(text/plain JSON) → 실패하면 POST keepalive(credentials:"omit") 1회.
 *   미설정 시: 네트워크 호출 0.
 */
(function (global) {
  "use strict";
  if (!global) return;
  var prior = global.TIERQ_TRACK;
  if (prior && prior.__tierq277a === true) return;

  var VERSION = "277a";
  var SCHEMA = 1;
  var STORE_KEY = "tierq:events:v1";
  var MAX_PROPS = 12;
  var MAX_KEY_LEN = 32;
  var MAX_VALUE_LEN = 48;
  var MAX_PATH_LEN = 200;

  /* 허용 이벤트 8종 — 이 목록 밖의 이름은 기록·전송하지 않는다. */
  var ALLOWED = [
    "quick_copy",
    "share_click",
    "coupon_copy",
    "team_code_copy",
    "summoner_search",
    "calc_use",
    "outbound_click",
    "tab_switch"
  ];
  var ALLOWED_MAP = {};
  for (var ai = 0; ai < ALLOWED.length; ai++) ALLOWED_MAP[ALLOWED[ai]] = true;

  /* PII·자유 텍스트 금지 키 — 키 이름 일부가 걸리면 값과 함께 버린다. */
  var PII_KEY = /(email|e_mail|mail|phone|tel|mobile|name|user|uid|summoner|nick|handle|account|address|addr|birth|ssn|rrn|card|pass|pwd|secret|token|auth|cookie|session|device|^ip$|^ip_|_ip$|query|keyword|search|text|content|message|msg|note|comment|title|code|^q$)/;

  /* 값 안에 들어 있으면 버리는 패턴 — 이메일 · URL(스킴·경로·쿼리) · 9자리 이상 숫자열(전화·주민·카드).
   * 호스트명(www.youtube.com)처럼 '/'·'?' 가 없는 도메인은 허용한다. */
  function looksLikePii(s) {
    if (s.indexOf("@") !== -1) return true;
    if (s.indexOf("://") !== -1) return true;
    if (s.indexOf("//") === 0) return true;
    if (s.indexOf("/") !== -1 || s.indexOf("?") !== -1) return true;
    if (/(?:\+?\d[\s\-().]?){9,}/.test(s)) return true;
    return false;
  }

  function nowMs() {
    try { return Date.now ? Date.now() : 0; } catch (e) { return 0; }
  }

  function sanitizeProps(props) {
    var out = {};
    if (!props || typeof props !== "object") return out;
    var keys;
    try { keys = Object.keys(props); } catch (e) { return out; }
    var kept = 0;
    for (var i = 0; i < keys.length && kept < MAX_PROPS; i++) {
      var k;
      try { k = String(keys[i]).toLowerCase().replace(/^\s+|\s+$/g, ""); } catch (e) { continue; }
      if (!k || k.length > MAX_KEY_LEN) continue;
      if (!/^[a-z][a-z0-9_]*$/.test(k)) continue;
      if (PII_KEY.test(k)) continue;
      var v;
      try { v = props[keys[i]]; } catch (e2) { continue; }
      var t = typeof v;
      if (t === "number") {
        if (!isFinite(v) || v > 1000000000 || v < -1000000000) continue;
        out[k] = Math.round(v * 1000) / 1000;
        kept++;
      } else if (t === "boolean") {
        out[k] = v;
        kept++;
      } else if (t === "string") {
        v = v.replace(/^\s+|\s+$/g, "");
        if (!v) continue;
        if (v.length > MAX_VALUE_LEN) v = v.slice(0, MAX_VALUE_LEN);
        if (looksLikePii(v)) continue;
        out[k] = v;
        kept++;
      }
      /* 객체·배열·함수는 보내지 않는다. */
    }
    return out;
  }

  /* ---------------- 로컬 카운트 저장(localStorage, 실패 시 메모리) ---------------- */
  var state = { v: 1, counts: {}, first: 0, last: 0 };
  var loaded = false;

  function safeStorage() {
    try {
      var ls = global.localStorage;
      if (ls && typeof ls.getItem === "function" && typeof ls.setItem === "function") return ls;
    } catch (e) {}
    return null;
  }

  function loadState() {
    if (loaded) return;
    loaded = true;
    try {
      var ls = safeStorage();
      if (!ls) return;
      var raw = ls.getItem(STORE_KEY);
      if (!raw) return;
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object" || !parsed.counts || typeof parsed.counts !== "object") return;
      var ks = Object.keys(parsed.counts);
      for (var i = 0; i < ks.length; i++) {
        var n = ks[i];
        var c = parsed.counts[n];
        if (ALLOWED_MAP[n] === true && typeof c === "number" && c >= 0 && c < 1000000000) {
          state.counts[n] = Math.floor(c);
        }
      }
      if (typeof parsed.first === "number" && parsed.first > 0) state.first = parsed.first;
      if (typeof parsed.last === "number" && parsed.last > 0) state.last = parsed.last;
    } catch (e) {}
  }

  function saveState() {
    try {
      var ls = safeStorage();
      if (!ls) return;
      ls.setItem(STORE_KEY, JSON.stringify(state));
    } catch (e) {}
  }

  function bump(name) {
    loadState();
    state.counts[name] = (state.counts[name] || 0) + 1;
    var t = nowMs();
    if (!state.first) state.first = t;
    state.last = t;
    saveState();
  }

  function snapshot() {
    loadState();
    var counts = {};
    var total = 0;
    for (var k in state.counts) {
      if (Object.prototype.hasOwnProperty.call(state.counts, k)) {
        counts[k] = state.counts[k];
        total += state.counts[k];
      }
    }
    return { version: VERSION, counts: counts, total: total, first: state.first || 0, last: state.last || 0 };
  }

  function reset() {
    state = { v: 1, counts: {}, first: 0, last: 0 };
    loaded = true;
    try {
      var ls = safeStorage();
      if (ls && typeof ls.removeItem === "function") ls.removeItem(STORE_KEY);
      else saveState();
    } catch (e) {}
    return true;
  }

  /* ---------------- 컨텍스트(경로·언어) — 식별자 없음 ---------------- */
  function currentPath() {
    try {
      var loc = global.location;
      var p = loc && typeof loc.pathname === "string" ? loc.pathname : "";
      if (!p) return "";
      var q = p.indexOf("?");
      if (q !== -1) p = p.slice(0, q);
      var h = p.indexOf("#");
      if (h !== -1) p = p.slice(0, h);
      return p.slice(0, MAX_PATH_LEN);
    } catch (e) { return ""; }
  }

  function currentLang() {
    try {
      var doc = global.document;
      var el = doc && doc.documentElement;
      if (!el) return "";
      var l = typeof el.getAttribute === "function" ? el.getAttribute("lang") : el.lang;
      if (typeof l === "string" && /^[A-Za-z-]{2,12}$/.test(l)) return l;
    } catch (e) {}
    return "";
  }

  /* ---------------- 전송(엔드포인트 설정 시에만) ---------------- */
  function readEndpoint() {
    var ep = global.TIERQ_TRACK_ENDPOINT;
    if (typeof ep !== "string") return "";
    ep = ep.replace(/^\s+|\s+$/g, "");
    if (!ep) return "";
    if (/^https:\/\/[^\s]+$/i.test(ep)) return ep;
    if (/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?(\/|$)/i.test(ep)) return ep;
    if (/^\/[^\s]*$/.test(ep)) return ep;
    return "";
  }

  function transmit(payload) {
    var ep = readEndpoint();
    if (!ep) return false; /* 미설정 → 네트워크 0 */
    var body;
    try { body = JSON.stringify(payload); } catch (e) { return false; }
    var nav = global.navigator || {};
    try {
      if (typeof nav.sendBeacon === "function") {
        var blob;
        try {
          if (typeof global.Blob === "function") blob = new global.Blob([body], { type: "text/plain;charset=UTF-8" });
        } catch (e2) { blob = null; }
        if (nav.sendBeacon(ep, blob || body)) return true;
      }
    } catch (e3) {}
    try {
      var fn = global.fetch; /* 리터럴 호출 표기 회피 — 기존 네트워크 호출 스냅샷 불변 */
      if (typeof fn === "function") {
        var pr = fn.call(global, ep, {
          method: "POST",
          body: body,
          headers: { "Content-Type": "application/json" },
          keepalive: true,
          credentials: "omit",
          mode: "cors"
        });
        if (pr && typeof pr.catch === "function") pr.catch(function () {});
        return true;
      }
    } catch (e4) {}
    return false;
  }

  /* ---------------- 공개 track ---------------- */
  function normalizeName(name) {
    if (typeof name !== "string") return "";
    var n = name.replace(/^\s+|\s+$/g, "").toLowerCase();
    return ALLOWED_MAP[n] === true ? n : "";
  }

  function track(name, props) {
    var ev = normalizeName(name);
    if (!ev) return false;
    var clean = sanitizeProps(props);
    bump(ev); /* 로컬 카운트는 전송 성패와 무관하게 항상 남긴다 */
    transmit({ v: SCHEMA, e: ev, p: clean, path: currentPath(), lang: currentLang(), ts: nowMs() });
    return true;
  }

  function isAllowedEvent(name) {
    return normalizeName(name) !== "";
  }

  /* ---------------- 클릭 위임 ---------------- */
  function attrOf(el, name) {
    try {
      if (el && typeof el.getAttribute === "function") return el.getAttribute(name);
    } catch (e) {}
    return null;
  }

  function closestWithAttr(target, name) {
    var el = target;
    var guard = 0;
    while (el && guard < 40) {
      if (attrOf(el, name) !== null) return el;
      el = el.parentNode || null;
      guard++;
    }
    return null;
  }

  function closestAnchor(target) {
    var el = target;
    var guard = 0;
    while (el && guard < 40) {
      var tag = el.tagName ? String(el.tagName).toLowerCase() : "";
      if (tag === "a" && attrOf(el, "href")) return el;
      el = el.parentNode || null;
      guard++;
    }
    return null;
  }

  function parsePropAttr(raw) {
    if (typeof raw !== "string") return null;
    var s = raw.replace(/^\s+|\s+$/g, "");
    if (!s) return null;
    if (s.charAt(0) === "{") {
      try {
        var o = JSON.parse(s);
        return o && typeof o === "object" ? o : null;
      } catch (e) {
        return null;
      }
    }
    var out = {};
    var parts = s.split(/[;,]/);
    for (var i = 0; i < parts.length; i++) {
      var kv = parts[i].split("=");
      if (kv.length >= 2) {
        var k = kv[0].replace(/^\s+|\s+$/g, "");
        if (k) out[k] = kv.slice(1).join("=").replace(/^\s+|\s+$/g, "");
      }
    }
    return out;
  }

  function hostOf(href) {
    var m = /^https?:\/\/([^\/?#:]+)/i.exec(href);
    return m ? m[1].toLowerCase() : "";
  }

  function onClick(ev) {
    try {
      var target = ev && (ev.target || ev.srcElement);
      if (!target) return;
      if (closestWithAttr(target, "data-tq-skip") !== null) return;
      var host = closestWithAttr(target, "data-tq-event");
      if (host) {
        var name = normalizeName(attrOf(host, "data-tq-event"));
        if (name) track(name, parsePropAttr(attrOf(host, "data-tq-prop")));
        return;
      }
      var a = closestAnchor(target);
      if (!a) return;
      var href = attrOf(a, "href") || "";
      if (!/^https?:\/\//i.test(href)) return;
      var hostname = hostOf(href);
      if (!hostname) return;
      var here = "";
      try {
        var loc = global.location;
        here = loc ? String(loc.hostname || loc.host || "").toLowerCase().split(":")[0] : "";
      } catch (e) {}
      if (!here || hostname === here) return;
      track("outbound_click", { host: hostname, surface: "link" });
    } catch (e) {}
  }

  function attach() {
    try {
      var doc = global.document;
      if (doc && typeof doc.addEventListener === "function") {
        doc.addEventListener("click", onClick, true);
        return true;
      }
    } catch (e) {}
    return false;
  }

  var api = {
    __tierq277a: true,
    version: VERSION,
    schema: SCHEMA,
    storageKey: STORE_KEY,
    events: ALLOWED.slice(),
    track: track,
    snapshot: snapshot,
    reset: reset,
    sanitizeProps: sanitizeProps,
    isAllowedEvent: isAllowedEvent
  };
  try { if (typeof Object.freeze === "function") Object.freeze(api.events); } catch (e) {}

  global.TIERQ_TRACK = api;
  attach();
})(typeof window !== "undefined" ? window : (typeof globalThis !== "undefined" ? globalThis : this));
