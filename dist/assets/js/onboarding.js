/* NEXA — 첫 방문 관심 게임 선택 (P1 #07, 의존성 없음)
   · nexa:onboarded:v1 이 없고 nexa:favs:v1 이 비어 있을 때만 한 번 뜹니다.
   · 고른 게임은 nexa:favs:v1 에 홈 즐겨찾기와 같은 형식으로 저장합니다
     — [{ slug, name, url, color, img }] — 로그인 없이 이 브라우저에만 남습니다.
   · 저장하면 storage 이벤트와 nexa:favs 이벤트를 함께 쏘아 홈(hub.js)·오늘의 NEXA(today.js)가
     바로 다시 그리게 합니다. /my/·/feed/ 등 다른 화면도 같은 키를 읽습니다.
   · '건너뛰기'는 선택 없이 nexa:onboarded:v1 만 남겨 다시 묻지 않습니다. */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var ONBOARD_KEY = "nexa:onboarded:v1";
  var MAX_FAVS = 12;

  var root = document.querySelector("[data-onboard]");
  if (!root) return;

  var panel = root.querySelector("[data-onboard-panel]");
  var grid = root.querySelector(".nx-onboard-grid");
  var doneBtn = root.querySelector("[data-onboard-done]");
  var hint = root.querySelector("[data-onboard-hint]");
  var opener = document.querySelector("[data-onboard-open]");
  var cards = root.querySelectorAll ? root.querySelectorAll("[data-onboard-game]") : [];
  var labels = readLabels();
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

  function open() {
    if (!root.hidden) return;
    lastFocus = document.activeElement || null;
    root.hidden = false;
    if (document.body && document.body.classList) document.body.classList.add("is-onboard-open");
    sync();
    var first = cards[0];
    if (first && typeof first.focus === "function") first.focus();
  }

  function close() {
    root.hidden = true;
    if (document.body && document.body.classList) document.body.classList.remove("is-onboard-open");
    if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus();
  }

  function finish() {
    write(ONBOARD_KEY, { v: 1, at: new Date().toISOString() });
  }

  /* --- 선택 완료: 고른 게임을 즐겨찾기에 합칩니다 --- */
  function save() {
    var picks = selected();
    if (!picks.length) return;
    var list = favourites();
    var have = {};
    list.forEach(function (item) { have[item.slug] = true; });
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
  if (opener) {
    opener.addEventListener("click", function (event) {
      event.preventDefault();
      open();
    });
  }
  document.addEventListener("keydown", function (event) {
    if (event.key !== "Escape" || root.hidden) return;
    skip();
  });
  /* 바깥을 눌러도 닫습니다(선택은 저장하지 않음). */
  if (panel) {
    panel.addEventListener("click", function (event) { event.stopPropagation(); });
  }

  /* --- 첫 방문 판단 --- */
  var onboarded = read(ONBOARD_KEY, null);
  if (onboarded) return;
  if (favourites().length) {
    /* 이미 ★로 즐겨찾기를 만든 사람에게는 묻지 않습니다. */
    finish();
    return;
  }
  if (grid && grid.children && grid.children.length) open();
})();
