/* NEXA — 공통 크롬 스크립트 (의존성 없음)
   base.html 페이지와 site/extra/ 독립 허브가 함께 씁니다.
   1) 좁은 화면에서 게임 메뉴를 여닫고
   2) 상단 '전체 게임' 장르 드롭다운을 클릭·ESC·바깥 클릭으로 엽니다.
   3) 독립 허브에 들어오면 '최근 방문' 기록을 남깁니다(허브의 최근 방문 바가 읽습니다).
   4) 페이지 조회·검색·카드/도구 클릭·즐겨찾기를 이 브라우저에 세어 두고(nexa:analytics:v1),
      진입 pageview·검색 제출 search 만 자사 이벤트 API(/api/events/*)로도 보냅니다(205-B). */
(function () {
  "use strict";

  /* --- 좁은 화면 메뉴 --- */
  var toggle = document.querySelector("[data-nx-nav-toggle]");
  var games = document.querySelector(".nx-games");
  if (toggle && games) {
    var setNav = function (open) {
      games.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    };
    toggle.addEventListener("click", function () {
      setNav(!games.classList.contains("is-open"));
    });
    document.addEventListener("click", function (event) {
      if (!games.classList.contains("is-open")) return;
      if (games.contains(event.target) || toggle.contains(event.target)) return;
      setNav(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.isComposing || event.keyCode === 229) return; /* 061-B IME 조합 취소와 구분 */
      if (event.key !== "Escape") return;
      if (!games.classList.contains("is-open")) return;
      setNav(false);
      toggle.focus();
    });
    /* 088-C 드로어: 안쪽 링크를 누르면 닫고(같은 페이지 해시 이동 포함),
       1100px을 넘으면 열린 상태를 남기지 않습니다. */
    games.addEventListener("click", function (event) {
      var node = event.target;
      while (node && node !== games && node.tagName !== "A") node = node.parentNode;
      if (node && node.tagName === "A") setNav(false);
    });
    if (typeof window !== "undefined" && typeof window.matchMedia === "function") {
      var drawerMq = window.matchMedia("(max-width: 1100px)");
      var onDrawerMq = function (event) { if (!event.matches) setNav(false); };
      if (typeof drawerMq.addEventListener === "function") drawerMq.addEventListener("change", onDrawerMq);
      else if (typeof drawerMq.addListener === "function") drawerMq.addListener(onDrawerMq);
    }
  }

  /* --- 언어 선택 드롭다운 --- */
  var langWrap = document.querySelector("[data-nx-lang]");
  if (langWrap) {
    var langBtn = langWrap.querySelector("[data-nx-lang-btn]");
    var langMenu = langWrap.querySelector("[data-nx-lang-menu]");
    if (langBtn && langMenu) {
      var langOpen = function () { return langMenu.hidden === false; };
      var setLang = function (open) {
        langMenu.hidden = !open;
        langBtn.setAttribute("aria-expanded", open ? "true" : "false");
      };
      langBtn.addEventListener("click", function () {
        setLang(langMenu.hidden === true);
      });
      /* 088-C: 방향키로 열고 이동합니다(메뉴 패턴 최소 계약). */
      var langItems = function () {
        return langMenu.querySelectorAll ? langMenu.querySelectorAll("a") : [];
      };
      langBtn.addEventListener("keydown", function (event) {
        if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
        event.preventDefault();
        setLang(true);
        var items = langItems();
        var target = event.key === "ArrowDown" ? items[0] : items[items.length - 1];
        if (target && target.focus) target.focus();
      });
      langMenu.addEventListener("keydown", function (event) {
        var items = langItems();
        if (!items.length) return;
        var index = -1;
        for (var i = 0; i < items.length; i += 1) {
          if (items[i] === document.activeElement) index = i;
        }
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
          event.preventDefault();
          var next = event.key === "ArrowDown"
            ? items[(index + 1) % items.length]
            : items[(index - 1 + items.length) % items.length];
          if (next && next.focus) next.focus();
        } else if (event.key === "Home" || event.key === "End") {
          event.preventDefault();
          var edge = event.key === "Home" ? items[0] : items[items.length - 1];
          if (edge && edge.focus) edge.focus();
        } else if (event.key === "Tab") {
          setLang(false);
        }
      });
      document.addEventListener("click", function (event) {
        if (!langOpen()) return;
        if (langWrap.contains(event.target)) return;
        setLang(false);
      });
      document.addEventListener("keydown", function (event) {
        if (event.isComposing || event.keyCode === 229) return;
        if (event.key !== "Escape" || !langOpen()) return;
        setLang(false);
        langBtn.focus();
      });
    }
  }

  /* --- '전체 게임' 드롭다운 --- */
  var mega = document.querySelector("[data-nx-mega]");
  if (!mega) return;
  var megaBtn = mega.querySelector("[data-nx-mega-btn]");
  var megaPanel = mega.querySelector("[data-nx-mega-panel]");
  if (!megaBtn || !megaPanel) return;

  var megaOpen = function () { return megaPanel.hidden === false; };
  var setMega = function (open) {
    megaPanel.hidden = !open;
    megaBtn.setAttribute("aria-expanded", open ? "true" : "false");
  };
  megaBtn.addEventListener("click", function () {
    setMega(megaPanel.hidden === true);
  });
  document.addEventListener("click", function (event) {
    if (!megaOpen()) return;
    if (mega.contains(event.target)) return;
    setMega(false);
  });
  document.addEventListener("keydown", function (event) {
    if (event.isComposing || event.keyCode === 229) return;
    if (event.key !== "Escape" || !megaOpen()) return;
    setMega(false);
    megaBtn.focus();
  });
  /* 드롭다운 안의 링크를 눌러 이동하면 메뉴를 닫아 둡니다. */
  megaPanel.addEventListener("click", function (event) {
    var node = event.target;
    while (node && node !== megaPanel && node.tagName !== "A") node = node.parentNode;
    if (node && node.tagName === "A") setMega(false);
  });
})();

  /* --- 최근 방문 기록 --- */
  /* base.html 페이지는 <body data-page> 를 갖습니다. 그것이 없는 페이지가 site/extra/ 독립 허브이므로,
     주소가 /<slug>/ 한 단계인지만 확인해 기록합니다(가이드·허브 홈은 기록하지 않습니다). */

(function recordVisit() {
  /* 독립 허브 방문 기록 */
    try {
      if (document.body && document.body.hasAttribute("data-page")) return;
      var canonical = document.querySelector('link[rel="canonical"]');
      if (!canonical) return;
      var path = (canonical.getAttribute("href") || "").replace(/^https?:\/\/[^/]+/, "");
      var match = path.match(/\/([a-z0-9][a-z0-9-]*)\/?$/);
      if (!match) return;
      var slug = match[1];
      if (slug === "ko" || slug === "en" || slug === "zh-hant") return;
      var titleEl = document.querySelector(".nx-brand-title");
      var title = titleEl ? (titleEl.textContent || "").trim() : slug;
      var key = "nexa:visited:v1";
      var list = [];
      try {
        var raw = window.localStorage.getItem(key);
        list = raw ? JSON.parse(raw) : [];
        if (!Array.isArray(list)) list = [];
      } catch (error) { list = []; }
      list = list.filter(function (item) { return item && item.slug && item.slug !== slug; });
      /* 허브 안 탭(#tab-...)까지 기억해 두면 '최근 방문'에서 보던 탭으로 바로 돌아갑니다. */
      var hash = /^#tab-[a-z0-9-]+$/.test(location.hash || "") ? location.hash : "";
      list.unshift({ slug: slug, title: title, url: path + hash, t: Date.now() });
      window.localStorage.setItem(key, JSON.stringify(list.slice(0, 8)));
    } catch (error) {}
  })();

/* --- 045-A: '전체 게임' 메가메뉴 맨 위 '내 게임·최근 방문' 행 ---
   홈 개인화 바는 홈에서만 보입니다. 즐겨찾기(nexa:favs:v1)·최근 방문(nexa:visited:v1)이
   있으면 어느 페이지에서든 메가메뉴를 열어 한 번에 내 게임으로 이동하게 합니다.
   기록이 없으면 행 자체를 숨긴 채로 둡니다(빈 행·안내 문구 없음). */
(function megaMine() {
  "use strict";
  var MAX_MINE = 6;

  /* 순수 함수 — 저장 배열을 받아 표시할 항목만 추립니다(즐겨찾기 먼저, 주소 중복 제거,
     지금 보고 있는 페이지는 제외). 테스트에서 그대로 호출합니다. */
  function mineItems(favs, visited, currentPath) {
    var seen = {};
    var out = [];
    function push(name, url, color, kind, slug) {
      var label = String(name || "").trim();
      var href = String(url || "").trim();
      if (!label || !href || seen[href] || (slug && seen["slug:" + slug])) return;
      if (currentPath && href.split("#")[0] === currentPath) return;
      seen[href] = true;
      if (slug) seen["slug:" + slug] = true;
      out.push({ name: label, url: href, color: String(color || ""), kind: kind });
    }
    (Array.isArray(favs) ? favs : []).forEach(function (item) {
      if (item) push(item.name, item.url, item.color, "fav", item.slug);
    });
    (Array.isArray(visited) ? visited : []).forEach(function (item) {
      if (item) push(item.title, item.url, item.color, "visited", item.slug);
    });
    return out.slice(0, MAX_MINE);
  }
  window.__NXMEGA__ = { mineItems: mineItems };

  try {
    var row = document.querySelector("[data-nx-mega-mine]");
    if (!row) return;
    var read = function (key) {
      try {
        var raw = window.localStorage.getItem(key);
        var list = raw ? JSON.parse(raw) : [];
        return Array.isArray(list) ? list : [];
      } catch (error) { return []; }
    };
    var escapeHtml = function (value) {
      return String(value === null || value === undefined ? "" : value)
        .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    };
    var items = mineItems(read("nexa:favs:v1"), read("nexa:visited:v1"),
      (typeof location !== "undefined" && location.pathname) || "");
    if (!items.length) return;
    var labelMy = row.getAttribute("data-label-my") || "";
    var labelVisited = row.getAttribute("data-label-visited") || "";
    var hasFav = items.some(function (item) { return item.kind === "fav"; });
    var head = hasFav ? labelMy : labelVisited;
    row.innerHTML =
      '<span class="nx-mega-mine-head">' + escapeHtml(head) + "</span>" +
      '<span class="nx-mega-mine-list">' + items.map(function (item) {
        var dot = item.color
          ? '<span class="nx-mega-mine-dot" aria-hidden="true" style="background:' +
            escapeHtml(item.color) + '"></span>'
          : "";
        var star = item.kind === "fav"
          ? '<span class="nx-mega-mine-star" aria-hidden="true">★</span>' : "";
        return '<a class="nx-mega-mine-item" href="' + escapeHtml(item.url) + '">' +
          dot + escapeHtml(item.name) + star + "</a>";
      }).join("") + "</span>";
    row.hidden = false;
  } catch (error) {}
})();

/* ==========================================================================
   이용자 행동 분석 (P2 #17) — nexa:analytics:v1
   --------------------------------------------------------------------------
   · 세는 것: 페이지 조회 · 검색어(결과 0건 포함) · 게임 카드/도구 클릭 · 즐겨찾기 토글
   · 남기는 곳: 기본은 이 브라우저의 localStorage 한 곳뿐입니다.
   · 운영 호스트에서 config.analytics.enabled=true 로 GA4 를 켠 경우에만, build.py 가 넣은
     호스트 가드 로더가 만든 gtag 로 같은 페이지에 있으면 외부로도 보냅니다(091-A).
     로컬·미리보기·테스트 주소·file: 에서는 gtag 로더가 동작하지 않고, gtag 가 있어도
     window.__NEXA_ANALYTICS_HOST__(운영 호스트)와 location.hostname 이 다르면 전달하지 않습니다.
     직접 넘길 때는 아래 한 줄이면 됩니다:
       window.NEXA_ANALYTICS.sink = function (name, params) { gtag('event', name, params); };
     외부로 나가는 params 는 sanitizeForForward 를 거칩니다(036):
     원본 검색어 q·title·label 은 길이/존재 버킷으로만, href 는 경로만 보냅니다.
     gtag 에는 추가로 page_location(쿼리·해시를 뺀 주소)과 page_referrer("")를 넘겨
     자동 수집되는 전체 URL·검색 파라미터·referrer 원문을 덮어씁니다(091-A).
   · 최소 이벤트 스펙(036): page_view · search/search_no_result · search_select ·
     select_game/select_item · favorite_toggle · tool_complete(완료 행동)
   · 직접 남길 때: window.NEXA_TRACK('custom_event', { key: 'value' })
   · 지우기/끄기: window.NEXA_ANALYTICS.clear() · window.NEXA_ANALYTICS.setEnabled(false)
   · Do Not Track / Global Privacy Control 이 켜져 있으면 자동 수집을 하지 않습니다.
   · 092-A 명시적 동의: build.py 로더가 있는 운영 페이지(__NEXA_ANALYTICS_CONFIGURED__)에서는
     localStorage `nexa:analytics:consent` === "granted" 이고 `nexa:analytics:optout` !== "1" 일 때만
     gtag 으로 보냅니다(동의 전·거부·철회 0건). 동의는 로더가 띄우는 배너에서 고릅니다.
   ========================================================================== */
(function nexaAnalytics() {
  "use strict";
  try {
    var KEY = "nexa:analytics:v1";
    var OPT_OUT_KEY = "nexa:analytics:optout";
    var CONSENT_KEY = "nexa:analytics:consent";
    var MAX_EVENTS = 120;      /* 최근 원본 이벤트 보관 수 (전송 대기 큐로 그대로 쓸 수 있음) */
    var MAX_TERMS = 40;        /* 기억하는 검색어 종류 */
    var MAX_TARGETS = 60;      /* 기억하는 클릭 대상 종류 */
    var SESSION_GAP = 30 * 60 * 1000;
    var SEARCH_IDLE = 800;     /* 입력이 멈춘 뒤 이만큼 지나면 한 건으로 셉니다 */

    var storage = null;
    try { storage = window.localStorage; } catch (error) { storage = null; }
    if (!storage) return;

    function readRaw(key) {
      try { return storage.getItem(key); } catch (error) { return null; }
    }
    function writeRaw(key, value) {
      try { storage.setItem(key, value); return true; } catch (error) { return false; }
    }
    function removeRaw(key) {
      try { storage.removeItem(key); } catch (error) {}
    }
    function privacyOptOut() {
      try {
        var nav = window.navigator || {};
        return nav.doNotTrack === "1" || window.doNotTrack === "1" || nav.globalPrivacyControl === true;
      } catch (error) { return false; }
    }

    function blank() {
      return {
        v: 1,
        first: 0,
        last: 0,
        sessions: 0,
        session_start: 0,
        pageviews: { total: 0, paths: {}, langs: {} },
        searches: { total: 0, empty: 0, terms: {} },
        clicks: { total: 0, items: {} },
        favorites: { add: 0, remove: 0, items: {} },
        events: []
      };
    }

    function load() {
      var raw = readRaw(KEY);
      if (!raw) return blank();
      var data = null;
      try { data = JSON.parse(raw); } catch (error) { data = null; }
      if (!data || typeof data !== "object" || data.v !== 1) return blank();
      var base = blank();
      for (var key in base) {
        if (!(key in data)) data[key] = base[key];
      }
      if (!data.pageviews.paths) data.pageviews.paths = {};
      if (!data.pageviews.langs) data.pageviews.langs = {};
      if (!data.searches.terms) data.searches.terms = {};
      if (!data.clicks.items) data.clicks.items = {};
      if (!data.favorites.items) data.favorites.items = {};
      if (!Array.isArray(data.events)) data.events = [];
      return data;
    }

    var store = load();
    if (readRaw(OPT_OUT_KEY) === "1") store.enabled = false;

    /* 122-B 푸터 Opt-Out 토글 — 로컬 분석 수집만 끄고 켭니다(GA 동의와 별개). */
    function renderOptOutToggles() {
      var off = readRaw(OPT_OUT_KEY) === "1";
      var btns = document.querySelectorAll('[data-component="FooterOptOutToggle"]');
      for (var i = 0; i < btns.length; i += 1) {
        btns[i].setAttribute("aria-pressed", off ? "true" : "false");
        var label = btns[i].getAttribute(off ? "data-label-on" : "data-label-off");
        if (label) btns[i].textContent = label;
      }
    }
    document.addEventListener("click", function (event) {
      var btn = event.target && event.target.closest
        ? event.target.closest('[data-component="FooterOptOutToggle"]') : null;
      if (!btn) return;
      if (readRaw(OPT_OUT_KEY) === "1") { removeRaw(OPT_OUT_KEY); store.enabled = true; }
      else { writeRaw(OPT_OUT_KEY, "1"); store.enabled = false; }
      save(); renderOptOutToggles();
    });
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", renderOptOutToggles);
    } else { renderOptOutToggles(); }

    function trim(map, limit) {
      /* 가장 오래 안 쓴 항목부터 버려 저장 크기를 묶어 둡니다. */
      var keys = Object.keys(map);
      if (keys.length <= limit) return map;
      keys.sort(function (a, b) { return (map[a].last || 0) - (map[b].last || 0); });
      for (var i = 0; i < keys.length - limit; i += 1) delete map[keys[i]];
      return map;
    }

    function save() {
      store.last = Date.now();
      trim(store.searches.terms, MAX_TERMS);
      trim(store.clicks.items, MAX_TARGETS);
      trim(store.favorites.items, MAX_TARGETS);
      if (store.events.length > MAX_EVENTS) store.events = store.events.slice(-MAX_EVENTS);
      writeRaw(KEY, JSON.stringify(store));
    }

    function clean(value, max) {
      return String(value === undefined || value === null ? "" : value)
        .replace(/\s+/g, " ")
        .trim()
        .slice(0, max || 80);
    }

    /* ---- GA4 / Plausible 로 넘길 준비 (기본은 아무 데도 보내지 않음) ----
       외부 전송 안전화(036): 원본 검색어 q · 결과 title · 클릭 label/item 은
       절대 그대로 보내지 않습니다. 길이/존재 여부 버킷으로만 바꿉니다.
       href/path 는 쿼리·해시를 떼어 경로만 보냅니다. 허용 목록 밖 키는 버립니다.
       로컬(localStorage) 기록은 기존대로 이 브라우저에만 남습니다. */
    var SAFE_KEYS = {
      slug: 1, game: 1, lang: 1, page: 1, results: 1, on: 1,
      tool: 1, action: 1, result: 1, count: 1,
      /* 173-B 비PII 분석 차원 — 아래 sanitize 에서 열거값·slug 형태로만 통과시킵니다. */
      device_class: 1, game_slug: 1
    };
    var DEVICE_CLASSES = { mobile: 1, tablet: 1, desktop: 1, unknown: 1 };
    function lenBucket(value) {
      var n = String(value === undefined || value === null ? "" : value).length;
      if (!n) return "0";
      if (n <= 2) return "1-2";
      if (n <= 5) return "3-5";
      if (n <= 10) return "6-10";
      if (n <= 20) return "11-20";
      return "21+";
    }
    function pathOnly(value) {
      var text = clean(value, 160);
      if (!text) return "";
      text = text.replace(/^https?:\/\/[^/]+/i, "");
      return text.split(/[?#]/)[0].slice(0, 120);
    }
    /* P1-6: 이메일·전화번호처럼 개인을 알아볼 수 있는 형태는 허용 필드에 우연히 들어와도 버립니다. */
    function scrubPII(value) {
      var text = String(value === undefined || value === null ? "" : value);
      if (!text) return "";
      if (/[^\s@]+@[^\s@]+\.[^\s@]+/.test(text)) return "";
      if (/\+?\d[\d\s-]{7,}\d/.test(text)) return "";
      return text;
    }
    function sanitizeForForward(params) {
      var out = {};
      params = params || {};
      for (var key in params) {
        if (!Object.prototype.hasOwnProperty.call(params, key)) continue;
        var value = params[key];
        if (key === "q" || key === "title" || key === "label" || key === "item") {
          out["has_" + key] = !!clean(value, 160);
          out[key + "_len"] = lenBucket(value);
        } else if (key === "href" || key === "path") {
          var p = scrubPII(pathOnly(value));
          if (p) out.path = p;
        } else if (key === "device_class") {
          /* 173-B: 뷰포트 너비 버킷 열거값만 — UA·화면 해상도 원문은 보내지 않습니다. */
          var dc = clean(value, 16).toLowerCase();
          if (DEVICE_CLASSES[dc]) out.device_class = dc;
        } else if (key === "game_slug") {
          /* 173-B: 소문자 slug 형태만 — 그 외 값은 차원 오염 방지를 위해 버립니다. */
          var gs = clean(value, 40).toLowerCase();
          if (/^[a-z0-9][a-z0-9-]*$/.test(gs)) out.game_slug = gs;
        } else if (SAFE_KEYS[key]) {
          out[key] = typeof value === "string" ? scrubPII(clean(value, 40)) : value;
        }
        /* 허용 목록 밖 키(ref·memo·email 등)는 외부로 보내지 않습니다. */
      }
      return out;
    }
    /* 091-A: GA4 호스트 게이트 — build.py ga4_loader_snippet 이 남긴 운영 호스트와
       현재 location.hostname 이 같을 때만 gtag 로 전달합니다. 로컬·미리보기·테스트·file: 은 0건.
       마커가 없는 기존 테스트·임베드 환경은 예전처럼 gtag 존재 여부만 봅니다. */
    function ga4HostAllowed() {
      try {
        var expected = window.__NEXA_ANALYTICS_HOST__;
        if (!expected) return true;
        var host = "";
        if (typeof location !== "undefined" && location) host = location.hostname || location.host || "";
        return String(host).toLowerCase() === String(expected).toLowerCase();
      } catch (error) { return false; }
    }
    /* 092-A: 명시적 분석 동의 — 로더가 있는 페이지에서만 요구합니다.
       (마커가 없는 단독 테스트·임베드 환경은 기존처럼 gtag 존재 여부만 봅니다.) */
    function analyticsConsentGranted() {
      try {
        if (!window.__NEXA_ANALYTICS_CONFIGURED__) return true;
        if (window.__NEXA_ANALYTICS_REVOKED__) return false;
        var ls = window.localStorage;
        if (!ls) return false;
        if (ls.getItem(OPT_OUT_KEY) === "1") return false;
        return ls.getItem(CONSENT_KEY) === "granted";
      } catch (error) { return false; }
    }
    function cleanPageLocation() {
      /* 전체 URL(page_location) 자동 전송을 막기 위해 쿼리·해시를 뺀 값만 넘깁니다. */
      try {
        var path = currentPath();
        var loc = typeof location !== "undefined" && location ? location : null;
        var origin = "";
        if (loc && loc.origin && loc.origin !== "null") origin = loc.origin;
        else if (loc && loc.protocol && loc.host) origin = loc.protocol + "//" + loc.host;
        return origin ? origin + path : path;
      } catch (error) { return ""; }
    }
    function forward(name, params) {
      var api = window.NEXA_ANALYTICS;
      var safe = sanitizeForForward(params);
      try {
        if (api && typeof api.sink === "function") { api.sink(name, safe); return; }
        /* 092-A: 문서당 외부 page_view 는 1회만 — 동의 직후 보정 전송이 먼저 나가도 중복 0. */
        if (name === "page_view" && window.__NEXA_PV_FORWARDED__) return;
        if (typeof window.gtag === "function" && ga4HostAllowed()
            && analyticsConsentGranted() && !window.__NEXA_ANALYTICS_REVOKED__) {
          var payload = {};
          for (var key in safe) {
            if (Object.prototype.hasOwnProperty.call(safe, key)) payload[key] = safe[key];
          }
          var loc = cleanPageLocation();
          if (loc) payload.page_location = loc;
          /* referrer 원문은 쿼리·개인정보가 섞일 수 있어 보내지 않습니다(자동 page_referrer 덮어쓰기). */
          payload.page_referrer = "";
          window.gtag("event", name, payload);
          if (name === "page_view") window.__NEXA_PV_FORWARDED__ = true;
          return;
        }
        if (typeof window.plausible === "function" && !window.__NEXA_ANALYTICS_REVOKED__) {
          window.plausible(name, { props: safe });
        }
      } catch (error) {}
    }

    /* ---- 173-B 비PII 분석 차원 ----
       device_class: 뷰포트 너비 버킷(mobile <768 · tablet <1200 · desktop)만 씁니다.
       UA·정확한 해상도·기기 모델은 수집하지 않습니다. game_slug: body[data-game]
       (빌드가 심은 게임 slug), 게임 페이지가 아니면 "hub". */
    function deviceClass() {
      try {
        var w = window.innerWidth;
        if (typeof w !== "number" || !isFinite(w) || w <= 0) return "unknown";
        return w < 768 ? "mobile" : w < 1200 ? "tablet" : "desktop";
      } catch (error) { return "unknown"; }
    }
    function gameSlug() {
      var g = clean(bodyAttr("data-game") || "", 40).toLowerCase();
      return /^[a-z0-9][a-z0-9-]*$/.test(g) ? g : "hub";
    }

    /* ---- 205-B 자사 이벤트 API (pageview · search) ----
       · 진입 시 pageview 1회, 검색 제출(Enter/제출 버튼/form submit) 시에만 search 1회.
         입력 중·idle(SEARCH_IDLE) 기록은 로컬/기존 forward 전용이며 이 API로 새지 않습니다.
       · GitHub Pages 호스트에서는 Vercel 절대 주소로, 그 외(Vercel·로컬 등)에서는 상대경로로 보냅니다.
       · opt-out·DNT/GPC 이면 보내지 않고 browser-id 도 만들지 않습니다. 실패는 조용히 무시합니다.
       · PII 형태(이메일·URL·전화·주민번호·카드·긴 숫자열, scripts/search_pii_guard.py 와 같은 범주)인
         검색어는 아예 보내지 않습니다. */
    var BROWSER_ID_KEY = "nexa:browser-id:v1";
    var EVENTS_API_ORIGIN = "https://goldmir-95-github-io.vercel.app";
    /* TIERQ 전환 준비 — 우선순위: ① build 가 심는 <meta name="nexa-events-api"> ② 호스트 감지 ③ 구 기본값 폴백 */
    var EVENTS_API_ORIGIN_TIERQ = "https://tierq-api.vercel.app";
    var SEARCH_DEDUP_MS = 1500; /* Enter+submit+버튼 클릭이 한 제출로 겹칠 때 1건으로 접는 창 */
    var lastSearchSent = { q: "", t: 0 };

    function eventsAllowed() {
      var host = "", port = "";
      try {
        host = String(location.hostname || "").toLowerCase();
        port = String(location.port || "");
      } catch (error) { host = ""; port = ""; }
      if ((host === "127.0.0.1" || host === "localhost") && port !== "3000") return false;
      return store.enabled !== false && readRaw(OPT_OUT_KEY) !== "1" && !privacyOptOut();
    }
    function browserId() {
      var existing = readRaw(BROWSER_ID_KEY);
      if (existing && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(existing)) {
        return existing.toLowerCase();
      }
      var id = "";
      try {
        if (window.crypto && typeof window.crypto.randomUUID === "function") id = window.crypto.randomUUID();
      } catch (error) { id = ""; }
      if (!id) {
        var bytes = new Array(16);
        try {
          var buf = new Uint8Array(16);
          window.crypto.getRandomValues(buf);
          for (var i = 0; i < 16; i += 1) bytes[i] = buf[i];
        } catch (error) {
          for (var j = 0; j < 16; j += 1) bytes[j] = Math.floor(Math.random() * 256);
        }
        bytes[6] = (bytes[6] & 0x0f) | 0x40;
        bytes[8] = (bytes[8] & 0x3f) | 0x80;
        var hex = bytes.map(function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
        id = hex.slice(0, 8) + "-" + hex.slice(8, 12) + "-" + hex.slice(12, 16) + "-" +
          hex.slice(16, 20) + "-" + hex.slice(20);
      }
      writeRaw(BROWSER_ID_KEY, id);
      return id;
    }
    function eventsApiOriginMeta() {
      try {
        var nodes = document.querySelectorAll ? document.querySelectorAll('meta[name="nexa-events-api"]') : [];
        for (var i = 0; i < nodes.length; i += 1) {
          var content = String((nodes[i] && nodes[i].getAttribute && nodes[i].getAttribute("content")) || "").replace(/\/+$/, "");
          if (/^https?:\/\/[^\s"'<>]+$/i.test(content)) return content;
        }
      } catch (error) {}
      return "";
    }
    function eventsApiOrigin() {
      var metaOrigin = eventsApiOriginMeta();
      if (metaOrigin) return metaOrigin;
      var host = "";
      try { host = String(location.hostname || "").toLowerCase(); } catch (error) { host = ""; }
      if (/\.github\.io$/.test(host)) return EVENTS_API_ORIGIN;
      /* Cloudflare Pages(tierq.pages.dev)에서는 정적 사이트와 다른 Vercel API 호스트로 보냅니다. */
      if (host === "tierq.pages.dev" || host === "www.tierq.pages.dev") return EVENTS_API_ORIGIN_TIERQ;
      return "";
    }
    function eventsEndpoint(kind) {
      var base = eventsApiOrigin();
      return base + "/api/events/" + kind;
    }
    function postEvent(kind, payload) {
      try {
        if (!eventsAllowed() || typeof fetch !== "function") return false;
        var request = fetch(eventsEndpoint(kind), {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
          keepalive: true,
          credentials: "omit"
        });
        if (request && typeof request.catch === "function") request.catch(function () {});
        return true;
      } catch (error) { return false; }
    }
    function containsPII(text) {
      var value = String(text || "");
      try { if (value.normalize) value = value.normalize("NFKC"); } catch (error) {}
      if (/[^\s@]+@[^\s@]+\.[^\s@]+/.test(value)) return true;
      if (/(?:https?:\/\/|www\.)/i.test(value)) return true;
      if (/(?:^|[^\d])\d{6}[- ]?\d{7}(?!\d)/.test(value)) return true;
      if (/(?:^|[^\d])(?:\d{4}[- ]?){3}\d{1,4}(?!\d)/.test(value)) return true;
      if (/(?:^|[^\d])\d(?:[- ]?\d){12,18}(?!\d)/.test(value)) return true;
      /* 날짜(2026-12-25)는 전화로 오인하지 않게 전화 검사에서만 지웁니다. */
      var noDate = value.replace(/(?:^|[^\d])\d{4}[-./]\d{1,2}[-./]\d{1,2}(?!\d)/g, " ");
      if (/(?:^|[^\d])\+?\d(?:[-.\s()]{0,2}\d){8,}/.test(noDate)) return true;
      if (/(?:^|[^\d])0\d{1,2}[-.\s]?\d{3,4}[-.\s]?\d{4}(?!\d)/.test(noDate)) return true;
      if (/(?:^|[^\d])1[5-9]\d{2}[-.\s]?\d{4}(?!\d)/.test(noDate)) return true;
      return false;
    }
    function sendPageViewEvent() {
      try {
        if (window.__NEXA_API_PV_SENT__ || !eventsAllowed()) return;
        var path = scrubPII(currentPath());
        if (!path || containsPII(path)) return;
        window.__NEXA_API_PV_SENT__ = true;
        postEvent("pageview", {
          browser_id: browserId(),
          path: path,
          lang: langOf(),
          device_class: deviceClass()
        });
      } catch (error) {}
    }
    function sendSearchEvent(term) {
      try {
        if (!eventsAllowed()) return;
        var full = clean(term, 500);
        if (!full || containsPII(full)) return;
        var query = clean(full, 80).toLowerCase();
        if (!query) return;
        var now = Date.now();
        if (query === lastSearchSent.q && now - lastSearchSent.t < SEARCH_DEDUP_MS) return;
        lastSearchSent = { q: query, t: now };
        var results = countResults();
        postEvent("search", {
          browser_id: browserId(),
          query: query,
          results: results >= 0 ? results : -1,
          lang: langOf(),
          game_slug: gameSlug()
        });
      } catch (error) {}
    }
    /* 제출로 볼 검색 입력: 전역 검색([data-search-input]) 또는 form 안의 검색 입력.
       form 없는 필터형 입력(로스터 필터 등)은 제출 개념이 없어 세지 않습니다. */
    function searchInputOf(node) {
      if (!node || !node.hasAttribute) return null;
      if (node.hasAttribute("data-search-input")) return node;
      if (node.tagName === "INPUT" && node.type === "search" && node.form) return node;
      return null;
    }
    function formSearchInput(form) {
      if (!form || typeof form.querySelector !== "function") return null;
      return form.querySelector("[data-search-input]") || form.querySelector('input[type="search"]');
    }

    /* ---- 한 건 기록 ---- */
    function record(name, params) {
      if (!name) return;
      if (store.enabled === false) return;
      var now = Date.now();
      if (!store.first) store.first = now;
      if (!store.session_start || now - store.session_start > SESSION_GAP) {
        store.session_start = now;
        store.sessions = (store.sessions || 0) + 1;
      }
      params = params || {};
      /* 173-B: 모든 이벤트에 차원을 붙입니다. 외부 전송은 기존 동의·호스트 게이트를 그대로 탑니다. */
      if (!params.device_class) params.device_class = deviceClass();
      if (!params.game_slug) params.game_slug = gameSlug();
      var event = { e: name, t: now };
      for (var key in params) {
        if (Object.prototype.hasOwnProperty.call(params, key)) event[key] = params[key];
      }
      store.events.push(event);
      save();
      forward(name, params);
    }

    /* ---- 1) 페이지 조회 ---- */
    function currentPath() {
      try {
        /* 주소만 셉니다 — 검색 파라미터·해시에 담긴 값은 남기지 않습니다. */
        return clean(location.pathname || "/", 120) || "/";
      } catch (error) { return "/"; }
    }

    function bodyAttr(name) {
      try {
        if (document.body && document.body.getAttribute) {
          var value = document.body.getAttribute(name);
          if (value) return value;
        }
      } catch (error) {}
      return "";
    }

    function langOf() {
      try {
        return clean((document.documentElement && document.documentElement.getAttribute("lang")) ||
          bodyAttr("data-lang") || "en", 16);
      } catch (error) { return "en"; }
    }

    function referrerHost() {
      try {
        var ref = document.referrer || "";
        if (!ref) return "";
        var host = ref.replace(/^https?:\/\//, "").split("/")[0];
        return host && host !== location.host ? clean(host, 60) : "";
      } catch (error) { return ""; }
    }

    function trackPageView() {
      /* P1-6: 중복 페이지뷰 방지 — 같은 문서에서 스크립트가 두 번 초기화돼도 page_view 는 1회만. */
      try {
        if (window.__NEXA_PV_SENT__) return;
        window.__NEXA_PV_SENT__ = true;
      } catch (error) {}
      var path = currentPath();
      store.pageviews.total = (store.pageviews.total || 0) + 1;
      store.pageviews.paths[path] = (store.pageviews.paths[path] || 0) + 1;
      var lang = langOf();
      store.pageviews.langs[lang] = (store.pageviews.langs[lang] || 0) + 1;
      record("page_view", {
        path: path,
        lang: lang,
        page: clean(bodyAttr("data-page") || "hub", 40),
        game: clean(bodyAttr("data-game") || "", 40),
        ref: referrerHost()
      });
      /* 205-B: 진입 1회 자사 API pageview (중복은 sendPageViewEvent 가 막습니다). */
      sendPageViewEvent();
    }

    /* ---- 2) 검색 — 결과 0건도 같이 셉니다 ---- */
    var searchTimer = null;
    var lastTerm = "";

    function countResults() {
      try {
        var list = document.querySelector("[data-search-results]");
        if (!list || !list.children) return -1;
        var empty = document.querySelector("[data-search-empty]");
        if (empty && empty.hidden === false) return 0;
        /* 114-A: 색인 로딩·로드 실패 중에는 결과 건수를 모릅니다(-1 = unknown).
           이때 목록에는 로딩 스켈레톤(li.quick-skeleton) 3개가 들어 있어 그대로 세면 0건이 결과 3건으로 집계됩니다. */
        var status = document.querySelector("[data-search-status]");
        if (status && status.hidden === false) return -1;
        if (typeof list.querySelectorAll === "function") {
          var skeletons = list.querySelectorAll(".quick-skeleton");
          if (skeletons && skeletons.length) return -1;
          var items = list.querySelectorAll('li[role="option"]');
          if (items && typeof items.length === "number") return items.length;
        }
        return list.children.length;
      } catch (error) { return -1; }
    }

    function trackSearch(term) {
      var query = clean(term, 60).toLowerCase();
      if (!query || query === lastTerm) return;
      lastTerm = query;
      var results = countResults();
      var empty = results === 0;
      store.searches.total = (store.searches.total || 0) + 1;
      if (empty) store.searches.empty = (store.searches.empty || 0) + 1;
      var entry = store.searches.terms[query] || { n: 0, empty: 0, last: 0 };
      entry.n += 1;
      if (empty) entry.empty += 1;
      entry.last = Date.now();
      store.searches.terms[query] = entry;
      record(empty ? "search_no_result" : "search", { q: query, results: results, lang: langOf() });
    }

    /* ---- 3) 클릭 — 게임 카드·도구·검색 결과 ---- */
    function closest(node, selector, stop) {
      var guard = 0;
      while (node && node !== stop && guard < 40) {
        if (node.closest) {
          var found = node.closest(selector);
          if (found) return found;
        } else if (node.matches && node.matches(selector)) {
          return node;
        }
        node = node.parentNode;
        guard += 1;
      }
      return null;
    }

    function trackClick(target) {
      var label = clean(target.getAttribute("data-label") || target.textContent || "", 60);
      var href = clean(target.getAttribute("href") || "", 160);
      var key = href || label;
      if (!key) return;
      store.clicks.total = (store.clicks.total || 0) + 1;
      var entry = store.clicks.items[key] || { n: 0, last: 0, label: label, href: href };
      entry.n += 1;
      entry.last = Date.now();
      store.clicks.items[key] = entry;
      record("select_item", { item: key, label: label, href: href, lang: langOf() });
    }

    function trackFavorite(button) {
      var slug = clean(button.getAttribute("data-fav-toggle") || "", 40);
      if (!slug) return;
      var on = button.getAttribute("aria-pressed") === "true";
      var entry = store.favorites.items[slug] || { n: 0, last: 0 };
      entry.n += 1;
      entry.last = Date.now();
      entry.on = on;
      store.favorites.items[slug] = entry;
      store.favorites[on ? "add" : "remove"] = (store.favorites[on ? "add" : "remove"] || 0) + 1;
      record("favorite_toggle", { slug: slug, on: on });
    }

    /* ---- 공개 훅 ---- */
    window.NEXA_TRACK = function (name, params) {
      try { record(clean(name, 40), params && typeof params === "object" ? params : null); } catch (error) {}
    };

    window.NEXA_ANALYTICS = {
      key: KEY,
      version: 1,
      sink: null,
      /* 외부(GA4 등)로 넘기는 payload 안전화 규칙 — JS 유닛 테스트·점검용 공개. */
      sanitize: sanitizeForForward,
      /* 173-B: 현재 페이지의 비PII 차원 — 점검·테스트용 공개(전송 아님). */
      dimensions: function () { return { device_class: deviceClass(), game_slug: gameSlug() }; },
      read: function () { return load(); },
      summary: function () {
        var data = load();
        var topTerms = Object.keys(data.searches.terms)
          .map(function (term) { return { q: term, n: data.searches.terms[term].n, empty: data.searches.terms[term].empty }; })
          .sort(function (a, b) { return b.n - a.n; })
          .slice(0, 10);
        var topItems = Object.keys(data.clicks.items)
          .map(function (item) { return { item: item, n: data.clicks.items[item].n, label: data.clicks.items[item].label }; })
          .sort(function (a, b) { return b.n - a.n; })
          .slice(0, 10);
        return {
          pageviews: data.pageviews,
          searches: { total: data.searches.total, empty: data.searches.empty, top: topTerms },
          clicks: { total: data.clicks.total, top: topItems },
          favorites: data.favorites,
          sessions: data.sessions,
          first: data.first,
          last: data.last
        };
      },
      clear: function () {
        store = blank();
        removeRaw(KEY);
        return true;
      },
      setEnabled: function (enabled) {
        store.enabled = enabled !== false;
        if (store.enabled) removeRaw(OPT_OUT_KEY);
        else { writeRaw(OPT_OUT_KEY, "1"); removeRaw(KEY); store = blank(); store.enabled = false; }
        return store.enabled;
      },
      enabled: function () { return store.enabled !== false; },
      /* 092-A: 이미 문서를 연 뒤 배너에서 허용을 누른 경우, 같은 문서의 page_view 를 딱 1회 보냅니다.
         (페이지를 열 때 이미 동의돼 있었다면 trackPageView 의 forward 가 먼저 보내므로 여기서는 0건) */
      onConsentGranted: function () {
        try {
          if (window.__NEXA_PV_FORWARDED__) return false;
          if (!analyticsConsentGranted()) return false;
          forward("page_view", {
            path: currentPath(),
            lang: langOf(),
            page: clean(bodyAttr("data-page") || "hub", 40),
            game: clean(bodyAttr("data-game") || "", 40),
            device_class: deviceClass(),
            game_slug: gameSlug(),
            ref: referrerHost()
          });
          return !!window.__NEXA_PV_FORWARDED__;
        } catch (error) { return false; }
      },
      /* 완료 행동(036 최소 스펙): 도구에서 목적을 이룬 순간만 셉니다.
         tool/action 은 slug 형태만 허용하고 원본 입력값은 받지 않습니다. */
      /* 210-B: search.js 칩 클릭 등 외부 제출 경로가 자사 API search 를 1회 보내는 공개 훅.
         PII 차단·1500ms 중복 창은 sendSearchEvent 가 그대로 적용합니다. */
      submitSearch: function (term) { sendSearchEvent(term); },
      trackComplete: function (tool, action) {
        try {
          var t = clean(tool, 40).toLowerCase().replace(/[^a-z0-9-]/g, "");
          var a = clean(action || "complete", 40).toLowerCase().replace(/[^a-z0-9-]/g, "");
          if (!t) return;
          record("tool_complete", { tool: t, action: a || "complete", game: clean(bodyAttr("data-game") || "", 40), lang: langOf() });
        } catch (error) {}
      }
    };

    if (store.enabled === false || privacyOptOut()) return;

    /* ---- 연결 ---- */
    function on(target, type, handler) {
      if (!target || typeof target.addEventListener !== "function") return;
      try { target.addEventListener(type, handler, type === "input" || type === "click" ? true : false); } catch (error) {}
    }

    trackPageView();

    on(document, "click", function (event) {
      try {
        var node = event.target;
        if (!node) return;
        /* 205-B: 검색 제출 버튼 클릭 = search 1회 (form submit 과 겹치면 중복 창이 접습니다). */
        var submitBtn = closest(node, '[data-search-submit], button[type="submit"], input[type="submit"]', document.body);
        if (submitBtn) {
          var submitInput = submitBtn.hasAttribute && submitBtn.hasAttribute("data-search-submit")
            ? document.querySelector("[data-search-input]")
            : formSearchInput(submitBtn.form);
          if (submitInput) sendSearchEvent(submitInput.value || "");
        }
        /* 209-B: 추천/인기/0건 폴백 칩·홈 인기 칩·오타 교정 칩 클릭 = 검색 제출 1회
           (Enter 제출과 동일 취급). search.js 가 같은 클릭으로 재검색·렌더한 뒤
           결과 건수를 세도록 한 틱 미루고, 중복 창이 연타를 1건으로 접습니다.
           입력 중(input) 기록은 기존대로 자사 API로 보내지 않습니다. */
        var chipBtn = closest(node, "[data-search-chip], [data-hot-term], [data-search-correct]", document.body);
        if (chipBtn) {
          var chipTerm = chipBtn.getAttribute("data-search-chip") ||
            chipBtn.getAttribute("data-hot-term") ||
            chipBtn.getAttribute("data-search-correct") || "";
          if (chipTerm) {
            var sendChipSearch = function () {
              trackSearch(chipTerm);
              sendSearchEvent(chipTerm);
            };
            if (typeof setTimeout === "function") setTimeout(sendChipSearch, 0);
            else sendChipSearch();
          }
        }
        var copyButton = closest(node, "[data-copy]", document.body);
        if (copyButton) {
          /* 복사 완료 행동만 셉니다 — 복사되는 값 자체는 기록·전송하지 않습니다. */
          window.NEXA_ANALYTICS.trackComplete("copy", "copy");
          return;
        }
        var favButton = closest(node, "[data-fav-toggle]", document.body);
        if (favButton) {
          /* hub.js 가 aria-pressed 를 바꾼 뒤에 읽어야 켜짐/꺼짐이 맞습니다. */
          if (typeof setTimeout === "function") {
            setTimeout(function () { try { trackFavorite(favButton); } catch (error) {} }, 0);
          } else {
            trackFavorite(favButton);
          }
          return;
        }
        var result = closest(node, "a.quick-result", document.body);
        if (result) {
          /* 210-B: 결과 클릭도 검색 제출로 셉니다(209-A 핸드오프 — Enter 제출이
             거의 없어 search_events 가 0행이던 원인). 검색어는 결과와 같은
             검색 박스에서 읽고, Enter 직후 클릭은 중복 창이 1건으로 접습니다. */
          var box = result.closest ? result.closest("[data-search-box]") : null;
          var input = (box && box.querySelector ? box.querySelector("[data-search-input]") : null) ||
            document.querySelector("[data-search-input]");
          record("search_select", {
            title: clean(result.querySelector ? (result.querySelector(".quick-result-title") || {}).textContent : "", 60),
            href: clean(result.getAttribute("href") || "", 160),
            q: clean(input && input.value, 60).toLowerCase(),
            lang: langOf()
          });
          if (input && input.value) sendSearchEvent(input.value);
          return;
        }
        var card = closest(node, "[data-slug]", document.body);
        if (card && card.getAttribute) {
          var anchor = closest(node, "a", card.parentNode || document.body);
          record("select_game", {
            slug: clean(card.getAttribute("data-slug") || "", 40),
            href: clean(anchor && anchor.getAttribute ? anchor.getAttribute("href") || "" : "", 160),
            lang: langOf()
          });
          return;
        }
        var tool = closest(node, ".hub-quick-list a, .nx-tile a, .nx-card a", document.body);
        if (tool) { trackClick(tool); }
      } catch (error) {}
    });

    on(document, "input", function (event) {
      try {
        var node = event.target;
        if (!node || !node.hasAttribute || !node.hasAttribute("data-search-input")) return;
        var value = node.value || "";
        if (!clean(value)) { lastTerm = ""; return; }
        if (typeof setTimeout !== "function") return;
        if (searchTimer) clearTimeout(searchTimer);
        searchTimer = setTimeout(function () {
          try { trackSearch(node.value || value); } catch (error) {}
        }, SEARCH_IDLE);
      } catch (error) {}
    });

    /* 검색창에서 엔터로 바로 결과를 열 때도 한 건 남깁니다.
       205-B: Enter 는 검색 제출이라 자사 API search 도 1회 보냅니다(IME 조합 확정 Enter 제외).
       입력 중 idle 기록(위 input 핸들러)은 API로 보내지 않습니다. */
    on(document, "keydown", function (event) {
      try {
        if (!event || event.key !== "Enter") return;
        if (event.isComposing || event.keyCode === 229 || event.which === 229) return;
        var node = searchInputOf(event.target);
        if (!node) return;
        if (node.hasAttribute("data-search-input")) trackSearch(node.value || "");
        sendSearchEvent(node.value || "");
      } catch (error) {}
    });

    /* 205-B: form 제출·제출 버튼 클릭도 검색 제출 1회로 셉니다.
       Enter 와 겹쳐 연달아 발생하는 경우 sendSearchEvent 의 중복 창이 1건으로 접습니다. */
    try {
      document.addEventListener("submit", function (event) {
        try {
          var input = formSearchInput(event.target);
          if (input) sendSearchEvent(input.value || "");
        } catch (error) {}
      }, true);
    } catch (error) {}
    /* 제출 버튼 클릭은 위 click 핸들러 안에서 함께 봅니다. */
  } catch (error) {
    /* 분석은 조용히 포기합니다 — 페이지 동작에 영향을 주지 않습니다. */
  }
})();

/* --- 079: PC 키보드 단축키 — '/' 검색창 포커스, Esc 검색어 지우기/포커스 해제 -----------------
   base.html 페이지(홈·허브 포함)는 app.js·search.js 가 같은 역할을 합니다(body[data-page]).
   독립 도구 페이지(/codes/ · /feed/ · /my/ · 게임 허브)에서 입력 중이 아닐 때만 동작하고,
   검색창 안에서 Esc 를 누르면 검색어를 지워 필터를 원래대로 돌립니다. */
(function () {
  "use strict";
  if (document.body && document.body.hasAttribute("data-page")) return;
  function isTyping(el) {
    if (!el) return false;
    var tag = el.tagName || "";
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || el.isContentEditable === true;
  }
  function isVisible(el) {
    if (!el || el.disabled) return false;
    if (el.closest && el.closest("[hidden]")) return false;
    var r = el.getBoundingClientRect ? el.getBoundingClientRect() : null;
    return !r || (r.width > 0 && r.height > 0);
  }
  function quickSearchInput() {
    var list = document.querySelectorAll('input[type="search"], [data-quick-search]');
    for (var i = 0; i < list.length; i += 1) {
      if (list[i].readOnly) continue;
      if (isVisible(list[i])) return list[i];
    }
    return null;
  }
  document.addEventListener("keydown", function (event) {
    if (event.defaultPrevented || event.isComposing || event.keyCode === 229 || event.which === 229) return;
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === "/" && !isTyping(event.target)) {
      var input = quickSearchInput();
      if (!input) return;
      event.preventDefault();
      if (input.focus) input.focus();
      if (input.value && input.select) { try { input.select(); } catch (error) {} }
      return;
    }
    if (event.key === "Escape") {
      var el = document.activeElement;
      if (!el || !isTyping(el)) return;
      if (el.type !== "search" && !(el.hasAttribute && el.hasAttribute("data-quick-search"))) return;
      if (el.value) {
        el.value = "";
        if (el.dispatchEvent) el.dispatchEvent(new Event("input", { bubbles: true }));
        event.preventDefault();
      } else if (el.blur) {
        el.blur();
        event.preventDefault();
      }
    }
  });
})();

/* ==========================================================================
   081 — 허브 공용 UX
   1) 리딤코드 복사/교환 버튼 클릭 시 ‘✓ 복사됨’ 1.5초 시각 피드백
      (079 /codes/ 의 is-copied 패턴을 원신·스타레일·명조·실버 팰리스 허브에도 적용)
   2) 슬림 ‘맨 위로 ↑’ 버튼 — 480px 이상 내려갔을 때만 등장.
      base.html 페이지에는 이미 [data-back-top] 이 있으니 중복 주입하지 않습니다.
   3) 하단 한 손 이동 바(#of-dock)가 있는 페이지는 body.has-of-dock 로 표시해
      맨 위로 버튼이 독과 겹치지 않게 CSS 안전 오프셋을 둡니다.
   ========================================================================== */
(function nx081HubUx() {
  "use strict";
  if (typeof document === "undefined" || !document.body) return;

  /* 3) 하단 독 존재 표시 */
  try {
    if (document.getElementById("of-dock")) document.body.classList.add("has-of-dock");
  } catch (error) {}

  /* 1) 복사/교환 시각 피드백 */
  try {
    {
      /* 209-B(C): 5대 주력 허브(실버·LoL·TFT·ARC·포켓몬) 복사 피드백 통일.
         기존 쿠폰/리딤 flash(‘✓ 복사됨’ 1.5초 + aria-live)를 3줄 답변·요약·
         링크·코드 복사 버튼까지 같은 공용 레이어로 확장합니다. 허브 인라인
         토스트/상태 문구는 그대로 두고, 버튼 완료 표시와 1.5초 복원만 맞춥니다.
         (기존에 라벨이 영구히 ‘복사됨’으로 남던 TFT 메모·포켓몬 파티/세팅·
         ARC 상세 링크도 이 복원 타이머로 원래 라벨로 돌아옵니다.) */
      var COPY_SELECTOR = ".gi-code, .sr-code, .wu-code, .sr-rail-code, button.coupon-code, [data-coupon-copy], .gi-redeem, .sr-redeem, .wu-redeem, .coupon-redeem, .sp-redeem, [data-coupon-redeem]"
        + ", [data-component=\"CopyButton\"], [aria-label=\"커뮤니티 3줄 답변 복사\"]"
        + ", [data-copy-link], [data-copy-build], [data-copy-rune], [data-lsx-share]"
        + ", button[onclick^=\"copyReport(\"]"
        + ", #dg-copy, #b070-memo, button[onclick^=\"m1aShare\"]"
        + ", #cmp-copy, #plan-share, #m-link, button[onclick^=\"copyPlan(\"]"
        + ", #party-copy, #party-share, #party-share-text, #detail-link, .build-copy"
        + ", .nx138-coupon, .nx140-share-copy, .nx138-sheet-copy, .nx144-copy";
      var copyTimers = (typeof WeakMap !== "undefined") ? new WeakMap() : null;
      var copyLabelOf = function (el) {
        if (!el || !el.querySelector) return null;
        var label = el.querySelector(".gi-code-badge, .sr-code-badge, .wu-code-badge, .coupon-copy");
        if (label) return label;
        if (el.classList && el.classList.contains("sr-rail-code")) {
          return el.querySelector("span") || null;
        }
        return null;
      };
      /* 263-B: 복사 완료 문구는 페이지 언어(documentElement.lang)로 분기 (가이드 코드복사와 같은 패턴) */
      var copiedLabel = function () {
        var lang = "";
        try { lang = String(document.documentElement.lang || "ko").toLowerCase(); } catch (error) {}
        return lang.indexOf("zh") === 0 ? "✓ 已複製"
          : lang.indexOf("en") === 0 ? "✓ Copied"
          : "✓ 복사됨";
      };
      /* 124-B 복사 토스트 UX 통일: 시각 피드백과 같은 문구를 단일 라이브 리전으로 안내 */
      var copyLive = null;
      var announceCopied = function () {
        try {
          if (!copyLive) {
            copyLive = document.createElement("div");
            copyLive.className = "nx-copy-live";
            copyLive.setAttribute("role", "status");
            copyLive.setAttribute("aria-live", "polite");
            copyLive.setAttribute("data-component", "CopyToast");
            document.body.appendChild(copyLive);
          }
          copyLive.textContent = "";
          window.setTimeout(function () { copyLive.textContent = copiedLabel(); }, 30);
        } catch (error) {}
      };
      var flashCopied = function (el, label) {
        if (!el || !el.classList) return;
        announceCopied();
        if (label && label._nxCopyOrig === undefined) label._nxCopyOrig = label.textContent;
        el.classList.add("is-copied");
        if (label) label.textContent = copiedLabel();
        var prev = copyTimers ? copyTimers.get(el) : null;
        if (prev) window.clearTimeout(prev);
        var timer = window.setTimeout(function () {
          el.classList.remove("is-copied");
          if (label && label._nxCopyOrig !== undefined) label.textContent = label._nxCopyOrig;
          if (copyTimers) copyTimers.delete(el);
        }, 1500);
        if (copyTimers) copyTimers.set(el, timer);
      };
      /* documentElement 에 붙여 다른 document 클릭 리스너(행동 집계 등)를 덮지 않습니다. */
      var copyRoot = document.documentElement;
      var onCopyClick = function (event) {
        var node = event.target;
        if (node && node.nodeType === 3) node = node.parentNode;
        while (node && node !== document.body && !(node.matches && node.matches(COPY_SELECTOR))) {
          node = node.parentNode;
        }
        if (!node || node === document.body) return;
        if (node.disabled) return;
        if (node.classList && node.classList.contains("is-dead")) return;
        if (node.getAttribute && node.getAttribute("aria-disabled") === "true") return;
        var label = copyLabelOf(node);
        /* 배지가 없는 복사 버튼(실버 팰리스 데스크톱 ‘복사’)·바로 교환 링크는 버튼 글자 자체를 바꿉니다.
           209-B(C): 아이콘 등 자식 요소가 있으면 textContent 교체가 그 마크업을
           지워 버리므로, 글자만 있는 버튼에서만 라벨을 바꾸고 나머지는
           is-copied 표시 + aria-live 안내만 합니다. */
        if (!label && !(node.children && node.children.length)) label = node;
        flashCopied(node, label);
      };
      if (copyRoot && typeof copyRoot.addEventListener === "function") {
        copyRoot.addEventListener("click", onCopyClick);
      }
    }
  } catch (error) {}

  /* 2) 슬림 맨 위로 버튼 주입 (기존 버튼이 있는 페이지는 건너뜀) */
  try {
    var hasExisting = document.querySelector("[data-back-top], .nx-back-top, .b069-top, [data-069b='back-top']");
    if (!hasExisting && document.body.nodeType === 1) {
      var backBtn = document.createElement("button");
      backBtn.type = "button";
      backBtn.className = "nx-back-top";
      backBtn.setAttribute("data-back-top", "");
      backBtn.setAttribute("aria-label", "맨 위로");
      backBtn.setAttribute("title", "맨 위로");
      backBtn.hidden = true;
      backBtn.innerHTML = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m18 15-6-6-6 6"/></svg>';
      document.body.appendChild(backBtn);
      var backRaf = 0;
      var syncBack = function () {
        backRaf = 0;
        var y = window.scrollY || (document.documentElement && document.documentElement.scrollTop) || 0;
        backBtn.hidden = y < 480;
      };
      var queueBack = function () {
        if (backRaf) return;
        if (typeof window.requestAnimationFrame === "function") {
          backRaf = window.requestAnimationFrame(syncBack);
        } else {
          syncBack();
        }
      };
      syncBack();
      window.addEventListener("scroll", queueBack, { passive: true });
      window.addEventListener("resize", queueBack, { passive: true });
      backBtn.addEventListener("click", function () {
        var reduce = false;
        try {
          reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
        } catch (error) {}
        try {
          window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
        } catch (error) {
          window.scrollTo(0, 0);
        }
      });
    }
  } catch (error) {}
})();

/* ==========================================================================
   083 — 가이드·공략 상세(.prose) 코드 블록 1클릭 복사 버튼
   · body[data-page="guide"] 의 .prose pre / .guide-body pre 우상단에 '복사' 버튼 주입
   · navigator.clipboard.writeText → 실패 시 textarea + execCommand fallback
   · 클릭 시 '✓ 복사됨' 1.5초 표시 후 원래 라벨 복원, aria-label 포함
   · 나중에 동적으로 추가된 코드 블록도 MutationObserver 로 처리
   ========================================================================== */
(function nx083GuideCodeCopy() {
  "use strict";
  try {
    if (typeof document === "undefined" || !document.body) return;
    if (document.body.getAttribute && document.body.getAttribute("data-page") !== "guide") return;
    if (typeof document.querySelectorAll !== "function" || typeof document.createElement !== "function") return;

    var lang = "";
    try { lang = String(document.documentElement.getAttribute("lang") || "ko").toLowerCase(); } catch (error) {}
    var labels = lang.indexOf("zh") === 0
      ? { copy: "複製", done: "✓ 已複製", fail: "複製失敗", aria: "複製代碼" }
      : lang.indexOf("en") === 0
        ? { copy: "Copy", done: "✓ Copied", fail: "Copy failed", aria: "Copy code" }
        : { copy: "복사", done: "✓ 복사됨", fail: "복사 실패", aria: "코드 복사" };

    var copyText = function (text, done) {
      var settled = false;
      var finish = function (ok) {
        if (settled) return;
        settled = true;
        done(!!ok);
      };
      var fallback = function () {
        try {
          var area = document.createElement("textarea");
          area.value = text;
          area.setAttribute("readonly", "readonly");
          area.style.position = "fixed";
          area.style.top = "-1000px";
          area.style.left = "-1000px";
          area.style.opacity = "0";
          document.body.appendChild(area);
          if (area.select) area.select();
          if (area.setSelectionRange) { try { area.setSelectionRange(0, text.length); } catch (error) {} }
          var copied = false;
          try { copied = !!(document.execCommand && document.execCommand("copy")); } catch (error) { copied = false; }
          if (area.parentNode) area.parentNode.removeChild(area);
          finish(copied);
        } catch (error) { finish(false); }
      };
      try {
        if (typeof navigator !== "undefined" && navigator.clipboard &&
            typeof navigator.clipboard.writeText === "function") {
          navigator.clipboard.writeText(text).then(function () { finish(true); }, function () { fallback(); });
          return;
        }
      } catch (error) {}
      fallback();
    };

    var decorate = function (pre) {
      if (!pre || pre.nodeType !== 1) return;
      if (pre.getAttribute && pre.getAttribute("data-code-copy-ready") === "1") return;
      var parent = pre.parentNode;
      if (!parent) return;
      if (parent.className && String(parent.className).indexOf("code-copy-wrap") !== -1) return;

      var wrap = document.createElement("div");
      wrap.className = "code-copy-wrap";
      parent.insertBefore(wrap, pre);
      wrap.appendChild(pre);
      if (pre.setAttribute) pre.setAttribute("data-code-copy-ready", "1");

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "code-copy-btn";
      if (btn.setAttribute) {
        btn.setAttribute("data-code-copy", "");
        btn.setAttribute("aria-label", labels.aria);
      }
      btn.textContent = labels.copy;

      var timer = null;
      var onCopy = function () {
        var codeEl = (pre.querySelector && (pre.querySelector("code") || pre)) || pre;
        var text = String((codeEl && (codeEl.innerText || codeEl.textContent)) ||
          (pre.innerText || pre.textContent) || "");
        text = text.replace(/\n+$/, "");
        copyText(text, function (ok) {
          btn.textContent = ok ? labels.done : labels.fail;
          if (btn.classList) {
            btn.classList.add(ok ? "is-copied" : "is-copy-failed");
            btn.classList.remove(ok ? "is-copy-failed" : "is-copied");
          }
          if (timer) window.clearTimeout(timer);
          timer = window.setTimeout(function () {
            btn.textContent = labels.copy;
            if (btn.classList) btn.classList.remove("is-copied", "is-copy-failed");
            timer = null;
          }, 1500);
        });
      };
      if (btn.addEventListener) btn.addEventListener("click", onCopy);
      wrap.appendChild(btn);
    };

    var decorateAll = function (root) {
      if (root && root.nodeType === 1 && root.matches && root.matches(".prose pre, .guide-body pre")) {
        decorate(root);
      }
      var scope = (root && typeof root.querySelectorAll === "function") ? root : document;
      if (typeof scope.querySelectorAll !== "function") return;
      Array.prototype.forEach.call(scope.querySelectorAll(".prose pre, .guide-body pre"), decorate);
    };

    decorateAll(document);

    try {
      var MO = (typeof window !== "undefined" && window.MutationObserver) ||
        (typeof MutationObserver !== "undefined" ? MutationObserver : null);
      if (MO && document.body) {
        new MO(function (records) {
          for (var i = 0; i < records.length; i++) {
            var added = (records[i] && records[i].addedNodes) || [];
            for (var j = 0; j < added.length; j++) {
              var node = added[j];
              if (node && node.nodeType === 1) decorateAll(node);
            }
          }
        }).observe(document.body, { childList: true, subtree: true });
      }
    } catch (error) {}
  } catch (error) {}
})();
