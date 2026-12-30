/* NEXA — 공통 스크립트 (의존성 없음)
   모바일 내비게이션 · 출시 카운트다운 · 통합 검색 오버레이 열기/닫기 */
(function () {
  "use strict";

  /* ---- 모바일 내비게이션 ---- */
  var toggle = document.querySelector("[data-nav-toggle]");
  var nav = document.getElementById("site-nav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  /* ---- 출시 카운트다운 ---- */
  var box = document.querySelector("[data-countdown]");
  var release = window.__RELEASE__;
  if (box && release && release.iso) {
    var target = new Date(release.iso).getTime();
    if (!isNaN(target)) {
      var cells = {
        days: box.querySelector("[data-unit='days']"),
        hours: box.querySelector("[data-unit='hours']"),
        minutes: box.querySelector("[data-unit='minutes']"),
        seconds: box.querySelector("[data-unit='seconds']")
      };
      var pad = function (n) { return n < 10 ? "0" + n : String(n); };
      var timer = null;
      var tick = function () {
        var diff = target - Date.now();
        if (diff <= 0) {
          box.classList.add("is-live");
          Object.keys(cells).forEach(function (key) {
            if (cells[key]) cells[key].textContent = "00";
          });
          var label = box.querySelector(".countdown-label");
          if (label && release.liveLabel) label.textContent = release.liveLabel;
          if (timer) clearInterval(timer);
          return;
        }
        var s = Math.floor(diff / 1000);
        if (cells.days) cells.days.textContent = String(Math.floor(s / 86400));
        if (cells.hours) cells.hours.textContent = pad(Math.floor((s % 86400) / 3600));
        if (cells.minutes) cells.minutes.textContent = pad(Math.floor((s % 3600) / 60));
        if (cells.seconds) cells.seconds.textContent = pad(s % 60);
      };
      tick();
      timer = setInterval(tick, 1000);
    }
  }

  /* ---- 통합 검색 오버레이 ---- */
  var overlay = document.querySelector("[data-search-overlay]");
  var lastFocus = null;
  /* 061-B modal-history: 오버레이가 열린 동안 히스토리 항목을 하나 쌓아
     뒤로가기가 페이지를 나가지 않고 검색만 닫게 합니다(URL 무변경). */
  var searchHistOpen = false;
  var searchPopClosing = false;

  function openSearch() {
    if (!overlay || !overlay.hidden) return;
    lastFocus = document.activeElement;
    overlay.hidden = false;
    if (!searchHistOpen) {
      searchHistOpen = true;
      try { history.pushState({ nexaModal: "search" }, "", location.href); } catch (e) {}
    }
    document.body.classList.add("is-search-open");
    var input = overlay.querySelector("[data-search-input]");
    if (input) {
      input.focus();
      input.dispatchEvent(new Event("focus"));
    }
  }

  function closeSearch() {
    if (!overlay || overlay.hidden) return;
    overlay.hidden = true;
    document.body.classList.remove("is-search-open");
    if (lastFocus && lastFocus.focus) lastFocus.focus();
    if (searchHistOpen) {
      searchHistOpen = false;
      if (!searchPopClosing) { try { history.back(); } catch (e) {} }
    }
  }
  if (typeof window.addEventListener === "function") window.addEventListener("popstate", function () {
    if (!searchHistOpen) return;
    searchPopClosing = true;
    closeSearch();
    searchPopClosing = false;
  });

  Array.prototype.forEach.call(document.querySelectorAll("[data-search-open]"), function (button) {
    button.addEventListener("click", openSearch);
  });
  Array.prototype.forEach.call(document.querySelectorAll("[data-search-close]"), function (button) {
    button.addEventListener("click", closeSearch);
  });

  document.addEventListener("keydown", function (event) {
    /* 061-B IME: 조합 중 Escape는 조합 취소이므로 오버레이를 닫지 않습니다. */
    if (event.isComposing || event.keyCode === 229 || event.which === 229) return;
    var tag = (event.target && event.target.tagName) || "";
    var typing = tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || (event.target && event.target.isContentEditable);
    /* 065-A 빠른 진입 — Ctrl/⌘+K 는 입력 중에도 검색을 엽니다. */
    if ((event.ctrlKey || event.metaKey) && !event.altKey &&
        String(event.key || "").toLowerCase() === "k") {
      event.preventDefault();
      openSearch();
      return;
    }
    if (event.key === "/" && !typing) {
      event.preventDefault();
      /* 074-E: 홈은 헤더의 통합 검색창으로 바로 포커스, 다른 페이지는 검색 모달. */
      var headInput = document.querySelector(".nh-top [data-search-input]");
      if (headInput && typeof headInput.focus === "function") {
        headInput.focus();
      } else {
        openSearch();
      }
      return;
    }
    if (event.key === "Escape") closeSearch();
  });

  /* ---- 라이트(기본) / 다크 테마 전환: 저장값이 없으면 밝은 테마가 기본 ----
     074-E: 홈처럼 html[data-theme-fixed] 로 테마를 고정한 페이지는 전환하지 않습니다. */
  var THEME_KEY = "nexa:theme:v1";
  var THEME_FIXED = null;
  try {
    THEME_FIXED = document.documentElement && document.documentElement.getAttribute
      ? document.documentElement.getAttribute("data-theme-fixed") : null;
  } catch (e) { THEME_FIXED = null; }
  if (THEME_FIXED !== "dark" && THEME_FIXED !== "light") THEME_FIXED = null;
  function applyTheme(next) {
    var mode = next === "light" ? "light" : "dark";
    try {
      if (document.documentElement) {
        if (mode === "light") document.documentElement.setAttribute("data-theme", "light");
        else document.documentElement.removeAttribute("data-theme");
      }
    } catch (e) {}
    Array.prototype.forEach.call(document.querySelectorAll("[data-theme-toggle]"), function (btn) {
      btn.setAttribute("aria-pressed", mode === "light" ? "true" : "false");
    });
    /* 088-A: 브라우저 크롬 색(theme-color)을 현재 테마의 --nx-bg 와 동기화
       다크 #0b0d12 · 라이트 #f7f8fa (nexa-chrome.css 통합 토큰과 같은 값) */
    try {
      var metaTheme = document.querySelector('meta[name="theme-color"]');
      if (metaTheme) metaTheme.setAttribute("content", mode === "light" ? "#f7f8fa" : "#0b0d12");
    } catch (e) {}
  }
  try {
    var savedTheme = window.localStorage && window.localStorage.getItem(THEME_KEY);
    if (THEME_FIXED) applyTheme(THEME_FIXED);
    else applyTheme(savedTheme === "dark" ? "dark" : "light");
  } catch (e) {}
  Array.prototype.forEach.call(document.querySelectorAll("[data-theme-toggle]"), function (btn) {
    btn.addEventListener("click", function () {
      if (THEME_FIXED) return;
      var cur = document.documentElement && document.documentElement.getAttribute("data-theme") === "light" ? "light" : "dark";
      var next = cur === "light" ? "dark" : "light";
      applyTheme(next);
      try { if (window.localStorage) window.localStorage.setItem(THEME_KEY, next); } catch (e) {}
    });
  });

  /* ---- 홈 첫 화면 중복 검색 버튼 정리 + 맨 위로 버튼 ---- */
  try {
    var topHeader = document.querySelector(".nx-top");
    var isHub = !!(document.body && document.body.getAttribute && document.body.getAttribute("data-page") === "hub");
    var backTop = document.querySelector("[data-back-top]");
    var syncScrollUi = function () {
      var y = window.scrollY || 0;
      if (topHeader && isHub && topHeader.classList) topHeader.classList.toggle("is-scrolled", y > 190);
      /* 081: 슬림 맨 위로 ↑ — 480px 이상 내려갔을 때만 등장 */
      if (backTop) backTop.hidden = y < 480;
      /* 066-A 모바일 홈: 히어로를 지나면 하단 검색 필로 빠른 진입 유지 */
      var sticky = document.querySelector("[data-sticky-search]");
      if (sticky) sticky.hidden = !(isHub && y > 520 && window.innerWidth <= 760);
    };
    syncScrollUi();
    if (window && typeof window.addEventListener === "function") {
      window.addEventListener("scroll", syncScrollUi, { passive: true });
    }
    if (backTop && typeof backTop.addEventListener === "function") {
      backTop.addEventListener("click", function () {
        var reduce = false;
        try {
          reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
        } catch (err) {}
        try {
          if (typeof window.scrollTo === "function") {
            window.scrollTo({ top: 0, behavior: reduce ? "auto" : "smooth" });
          }
        } catch (err) {
          if (typeof window.scrollTo === "function") window.scrollTo(0, 0);
        }
      });
    }
  } catch (e) {}

  /* ---- 081: 공략·가이드 상세 페이지 상단 2px 프리즘 읽기 진행률 바 ----
     긴 글을 읽는 동안 현재 위치를 시안→블루→바이올렛 라인으로 표시합니다.
     pointer-events: none · requestAnimationFrame 스로틀 · prefers-reduced-motion 존중. */
  try {
    var isGuidePage = !!(document.body && document.body.getAttribute &&
      document.body.getAttribute("data-page") === "guide");
    if (isGuidePage && document.body) {
      var progressBar = document.createElement("div");
      progressBar.className = "nx-read-progress";
      progressBar.setAttribute("aria-hidden", "true");
      var progressFill = document.createElement("i");
      progressBar.appendChild(progressFill);
      document.body.appendChild(progressBar);
      var progressRaf = 0;
      var updateReadProgress = function () {
        progressRaf = 0;
        var doc = document.documentElement;
        var max = (doc ? (doc.scrollHeight || 0) : 0) - (window.innerHeight || 0);
        var y = window.scrollY || (doc ? (doc.scrollTop || 0) : 0) || 0;
        var p = max > 0 ? Math.max(0, Math.min(1, y / max)) : 0;
        progressFill.style.transform = "scaleX(" + p.toFixed(4) + ")";
        progressBar.setAttribute("data-progress", String(Math.round(p * 100)));
      };
      var queueReadProgress = function () {
        if (progressRaf) return;
        if (typeof window.requestAnimationFrame === "function") {
          progressRaf = window.requestAnimationFrame(updateReadProgress);
        } else {
          updateReadProgress();
        }
      };
      updateReadProgress();
      if (typeof window.addEventListener === "function") {
        window.addEventListener("scroll", queueReadProgress, { passive: true });
        window.addEventListener("resize", queueReadProgress, { passive: true });
      }
    }
  } catch (e) {}

  /* 114-B: 가이드 목차 스크롤스파이 — 도구 점프 칩과 같은 aria-current="location" 정합 */
  try {
    var tocLinks = Array.prototype.slice.call(document.querySelectorAll(".guide-toc a[href^='#']"));
    if (tocLinks.length && "IntersectionObserver" in window) {
      var tocById = {};
      tocLinks.forEach(function (a) { tocById[a.getAttribute("href").slice(1)] = a; });
      var tocIo = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) {
          if (!e.isIntersecting || !tocById[e.target.id]) return;
          tocLinks.forEach(function (a) {
            var on = a === tocById[e.target.id];
            a.classList.toggle("is-current", on);
            if (on) a.setAttribute("aria-current", "location");
            else a.removeAttribute("aria-current");
          });
          var cur = tocById[e.target.id];
          if (cur.scrollIntoView) { try { cur.scrollIntoView({ block: "nearest", inline: "nearest" }); } catch (err) {} }
        });
      }, { rootMargin: "-30% 0px -60% 0px" });
      tocLinks.forEach(function (a) {
        var target = document.getElementById(a.getAttribute("href").slice(1));
        if (target) tocIo.observe(target);
      });
    }
  } catch (e) {}

  /* night-0330: 가이드 섹션 앵커 복사 — 제목 옆 # 클릭 시 섹션 링크 복사.
     복사 실패 시 기본 앵커 이동으로 폴백해 주소창에서 복사할 수 있게 둔다. */
  try {
    var guideAnchors = Array.prototype.slice.call(
      document.querySelectorAll("[data-guide-anchor]"));
    guideAnchors.forEach(function (a) {
      a.addEventListener("click", function (ev) {
        var hash = a.getAttribute("href") || "";
        if (hash.charAt(0) !== "#") return;
        var url;
        try { url = new URL(hash, window.location.href).href; }
        catch (err) { url = window.location.href.split("#")[0] + hash; }
        var markCopied = function () {
          var span = a.querySelector("span");
          if (span && !a._anchorTimer) {
            span.textContent = a.getAttribute("data-copied-label") || "✓";
          }
          a.classList.add("is-copied");
          try { window.history.replaceState(null, "", hash); } catch (err) {}
          clearTimeout(a._anchorTimer);
          a._anchorTimer = setTimeout(function () {
            a.classList.remove("is-copied");
            if (span) span.textContent = "#";
            a._anchorTimer = 0;
          }, 1600);
        };
        var fallbackCopy = function () {
          var ta = document.createElement("textarea");
          ta.value = url;
          ta.style.position = "fixed"; ta.style.opacity = "0";
          document.body.appendChild(ta); ta.select();
          var ok = false;
          try { ok = document.execCommand("copy"); } catch (err) {}
          ta.remove();
          if (ok) markCopied();
          else window.location.hash = hash.slice(1);
        };
        ev.preventDefault();
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(url).then(markCopied, fallbackCopy);
        } else {
          fallbackCopy();
        }
      });
    });
  } catch (e) {}

  window.__MIRUI__ = { openSearch: openSearch, closeSearch: closeSearch, applyTheme: applyTheme };
})();
