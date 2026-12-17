/* NEXA — 첫 방문 비차단형 관심 게임 선택 (의존성 없음)
   · 첫 방문(nexa:onboarded:v1 없음 & nexa:favs:v1 비어 있음) 시 강제 모달 대신
     메인 화면 내부의 비차단형 영역([data-onboard])으로 자연스럽게 노출됩니다.
   · 고른 게임은 nexa:favs:v1 에 홈 즐겨찾기와 같은 형식으로 저장합니다
     — [{ slug, name, url, color, img }] — 로그인 없이 이 브라우저에만 남습니다.
   · 저장하면 storage 이벤트와 nexa:favs 이벤트를 함께 쏘아 홈(hub.js)·오늘의 NEXA(today.js)가
     바로 다시 그리게 합니다.
   · '건너뛰기'/닫기(×)/Escape 는 선택 없이 nexa:onboarded:v1 만 남기고 영역을 접으며,
     [data-onboard-open] 버튼으로 언제든 다시 열어 기존 즐겨찾기를 유지한 채 편집할 수 있습니다. */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var ONBOARD_KEY = "nexa:onboarded:v1";
  var MAX_FAVS = 12;

  var root = document.querySelector("[data-onboard]");
  if (!root) return;

  var grid = root.querySelector(".nx-onboard-grid");
  var doneBtn = root.querySelector("[data-onboard-done]");
  var hint = root.querySelector("[data-onboard-hint]");
  var openers = document.querySelectorAll ? document.querySelectorAll("[data-onboard-open]") : [];
  var opener = openers && openers.length ? openers[0] : document.querySelector("[data-onboard-open]");
  var cards = root.querySelectorAll ? root.querySelectorAll("[data-onboard-game]") : [];
  var labels = readLabels();
  var openedManually = false;
  var lastFocus = null;

  function readLabels() {
    var el = document.querySelector("[data-onboard-labels]");
    if (!el) return { picked: "{n}" };
    try {
      var parsed = JSON.parse(el.textContent || el.innerHTML || "{}");
      return { picked: parsed.picked || "{n}" };
    } catch (error) {
      return { picked: "{n}" };
    }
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

  function write(key, value) {
    try { window.localStorage.setItem(key, JSON.stringify(value)); } catch (error) {}
  }

  function favourites() {
    var list = read(FAV_KEY, []);
    if (!Array.isArray(list)) return [];
    return list.filter(function (item) { return item && item.slug; });
  }

  /* 같은 문서의 다른 스크립트(hub.js·today.js)와 다른 탭(/my/ 등)에 알립니다. */
  function notify() {
    var raw = null;
    try { raw = window.localStorage.getItem(FAV_KEY); } catch (error) {}
    try {
      var event;
      try {
        event = new StorageEvent("storage", { key: FAV_KEY, newValue: raw });
      } catch (error) {
        event = new Event("storage");
        event.key = FAV_KEY;
      }
      window.dispatchEvent(event);
    } catch (error) {}
    try { window.dispatchEvent(new Event("nexa:favs")); } catch (error) {}
  }

  function selected() {
    var picks = [];
    Array.prototype.forEach.call(cards, function (card) {
      if (card.getAttribute("aria-pressed") === "true") picks.push(card);
    });
    return picks;
  }

  function syncFromFavorites() {
    var mine = {};
    favourites().forEach(function (item) { mine[item.slug] = true; });
    Array.prototype.forEach.call(cards, function (card) {
      var slug = card.getAttribute("data-onboard-game");
      card.setAttribute("aria-pressed", slug && mine[slug] ? "true" : "false");
    });
  }

  function syncOpeners(isOpen) {
    var list = openers && openers.length ? openers : (opener ? [opener] : []);
    Array.prototype.forEach.call(list, function (btn) {
      if (btn && btn.setAttribute) btn.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
  }

  function sync() {
    var picks = selected();
    Array.prototype.forEach.call(cards, function (card) {
      var on = card.getAttribute("aria-pressed") === "true";
      card.className = String(card.className || "").replace(/\s*is-on/g, "") + (on ? " is-on" : "");
    });
    if (doneBtn) {
      doneBtn.disabled = picks.length === 0;
      doneBtn.textContent = picks.length
        ? labels.picked.replace("{n}", String(picks.length))
        : (doneBtn.getAttribute("data-label-idle") || doneBtn.textContent);
    }
    if (hint) hint.hidden = picks.length > 0;
  }

  function open(manual) {
    openedManually = !!manual;
    if (manual) lastFocus = document.activeElement || null;
    syncFromFavorites();
    root.hidden = false;
    syncOpeners(true);
    sync();
    if (manual) {
      if (typeof root.scrollIntoView === "function") {
        try { root.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch (e) {}
      }
      var first = cards[0];
      if (first && typeof first.focus === "function") first.focus();
    }
  }

  function close() {
    root.hidden = true;
    syncOpeners(false);
    if (openedManually && lastFocus && typeof lastFocus.focus === "function") {
      lastFocus.focus();
    }
    openedManually = false;
  }

  function finish() {
    write(ONBOARD_KEY, { v: 1, at: new Date().toISOString() });
  }

  /* --- 선택 완료: 고른 게임을 즐겨찾기에 반영(기존 비온보딩 즐겨찾기 유지) --- */
  function save() {
    var picks = selected();
    if (!picks.length) return;
    var existing = favourites();
    var onboardSlugs = {};
    Array.prototype.forEach.call(cards, function (card) {
      var s = card.getAttribute("data-onboard-game");
      if (s) onboardSlugs[s] = true;
    });
    var pickedMap = {};
    picks.forEach(function (card) {
      var s = card.getAttribute("data-onboard-game");
      if (s) pickedMap[s] = card;
    });

    /* 기존 저장 순서를 최대한 보존하되, 이번 선택에서 해제한 온보딩 항목만 제거하고 새 선택을 추가 */
    var list = [];
    var have = {};
    existing.forEach(function (item) {
      if (!item || !item.slug) return;
      if (onboardSlugs[item.slug] && !pickedMap[item.slug]) return;
      if (have[item.slug]) return;
      list.push(item);
      have[item.slug] = true;
    });
    picks.forEach(function (card) {
      var slug = card.getAttribute("data-onboard-game");
      if (!slug || have[slug]) return;
      list.push({
        slug: slug,
        name: card.getAttribute("data-onboard-name") || slug,
        url: card.getAttribute("data-onboard-url") || "",
        color: card.getAttribute("data-onboard-color") || "",
        img: card.getAttribute("data-onboard-img") || ""
      });
      have[slug] = true;
    });
    write(FAV_KEY, list.slice(-MAX_FAVS));
    finish();
    close();
    notify();
  }

  function skip() {
    finish();
    close();
  }

  /* --- 이벤트 --- */
  Array.prototype.forEach.call(cards, function (card) {
    card.addEventListener("click", function () {
      var on = card.getAttribute("aria-pressed") === "true";
      card.setAttribute("aria-pressed", on ? "false" : "true");
      sync();
    });
  });

  Array.prototype.forEach.call(root.querySelectorAll("[data-onboard-skip]"), function (button) {
    button.addEventListener("click", skip);
  });
  if (doneBtn) doneBtn.addEventListener("click", save);

  var openerList = openers && openers.length ? openers : (opener ? [opener] : []);
  Array.prototype.forEach.call(openerList, function (btn) {
    if (!btn) return;
    btn.addEventListener("click", function (event) {
      if (event && event.preventDefault) event.preventDefault();
      if (root.hidden) open(true);
      else close();
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || root.hidden) return;
    skip();
  });

  /* --- 첫 방문 판단 (비차단형 자동 펼침, 스크롤/포커스 강탈 없음) --- */
  var onboarded = read(ONBOARD_KEY, null);
  if (onboarded) {
    syncOpeners(false);
    return;
  }
  if (favourites().length) {
    finish();
    syncOpeners(false);
    return;
  }
  if (grid && grid.children && grid.children.length) open(false);
})();
