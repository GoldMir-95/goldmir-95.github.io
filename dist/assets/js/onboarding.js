/* NEXA — 첫 방문 비차단형 관심 게임 설정 V3 (의존성 없음)
   · 첫 방문(nexa:onboarded:v1 없음 & nexa:favs:v1 비어 있음) 시
     한 줄 안내([data-onboard-prompt])만 간결하게 표시합니다.
   · 사용자가 '설정하기'([data-onboard-expand])를 누르면 게임 선택 영역([data-onboard-panel])이
     자연스럽게 펼쳐지며, 고른 게임은 nexa:favs:v1 에 저장합니다.
   · 이미 설정했거나 닫기/Escape 를 누른 사용자에게는 반복 안내하지 않으며,
     [data-onboard-open]('편집'·'관심 게임 설정')으로 언제든 다시 열어 편집할 수 있습니다. */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var ONBOARD_KEY = "nexa:onboarded:v1";
  var MAX_FAVS = 12;

  var root = document.querySelector("[data-onboard]");
  if (!root) return;

  var promptBar = root.querySelector ? root.querySelector("[data-onboard-prompt]") : null;
  var panel = root.querySelector ? root.querySelector("[data-onboard-panel]") : null;
  var expandBtn = root.querySelector ? root.querySelector("[data-onboard-expand]") : null;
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

  function syncOpeners(isExpanded) {
    var list = openers && openers.length ? openers : (opener ? [opener] : []);
    Array.prototype.forEach.call(list, function (btn) {
      if (btn && btn.setAttribute) btn.setAttribute("aria-expanded", isExpanded ? "true" : "false");
    });
    if (expandBtn && expandBtn.setAttribute) {
      expandBtn.setAttribute("aria-expanded", isExpanded ? "true" : "false");
    }
    var popPick = document.querySelector ? document.querySelector("[data-popular-pick]") : null;
    if (popPick) {
      var hasFavs = favourites().length > 0;
      var promptShowing = !root.hidden && promptBar && !promptBar.hidden;
      popPick.hidden = hasFavs || promptShowing;
    }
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

  function showPrompt() {
    root.hidden = false;
    if (promptBar) promptBar.hidden = false;
    if (panel) panel.hidden = true;
    syncOpeners(false);
  }

  function openPicker(manual) {
    openedManually = !!manual;
    if (manual) lastFocus = document.activeElement || null;
    syncFromFavorites();
    root.hidden = false;
    if (promptBar) promptBar.hidden = true;
    if (panel) panel.hidden = false;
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
    if (promptBar) promptBar.hidden = true;
    if (panel) panel.hidden = true;
    syncOpeners(false);
    if (openedManually && lastFocus && typeof lastFocus.focus === "function") {
      lastFocus.focus();
    }
    openedManually = false;
  }

  function finish() {
    write(ONBOARD_KEY, { v: 1, at: new Date().toISOString() });
  }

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

  if (expandBtn) {
    expandBtn.addEventListener("click", function () { openPicker(true); });
  }
  Array.prototype.forEach.call(root.querySelectorAll("[data-onboard-skip]"), function (button) {
    button.addEventListener("click", skip);
  });
  if (doneBtn) doneBtn.addEventListener("click", save);

  var openerList = openers && openers.length ? openers : (opener ? [opener] : []);
  Array.prototype.forEach.call(openerList, function (btn) {
    if (!btn) return;
    btn.addEventListener("click", function (event) {
      if (event && event.preventDefault) event.preventDefault();
      var pickerOpen = !root.hidden && (!panel || !panel.hidden);
      if (pickerOpen) close();
      else openPicker(true);
    });
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || root.hidden) return;
    if (panel && panel.hidden) return;
    skip();
  });

  /* 즐겨찾기가 외부(카드 ★ 클릭 등)에서 추가되면 첫 방문 안내를 자동으로 접고 버튼 상태를 맞춥니다. */
  try {
    if (window && typeof window.addEventListener === "function") {
      window.addEventListener("nexa:favs", function () {
        if (favourites().length && !root.hidden && promptBar && !promptBar.hidden) {
          finish();
          close();
        } else {
          syncOpeners(!root.hidden && (!panel || !panel.hidden));
        }
      });
    }
  } catch (error) {}

  /* --- 첫 방문 판단: 한 줄 안내만 가볍게 표시(강제 팝업·스크롤 잠금 없음) --- */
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
  if (grid && grid.children && grid.children.length) {
    if (promptBar) showPrompt();
    else openPicker(false);
  }
})();
