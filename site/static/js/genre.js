/* NEXA — 홈 장르 필터·정렬·보기 (의존성 없음)
   홈(/{lang}/)의 '전체 · 장르…' 탭을 누르면 같은 화면에서 게임 카드를 바로 걸러 줍니다.
   ?genre=battle 같은 주소로 들어와도 그 장르로 열립니다(상단 드롭다운의 '전체 보기' 링크). */
(function () {
  "use strict";

  var tabs = document.querySelectorAll("[data-genre-filter]");
  var cards = document.querySelectorAll("[data-genre-card]");
  if (!tabs.length || !cards.length) return;

  var blocks = document.querySelectorAll("[data-genre-group]");
  var live = null;
  try {
    live = document.createElement("p");
    live.className = "visually-hidden";
    live.setAttribute("aria-live", "polite");
    live.setAttribute("data-genre-live", "");
    if (tabs[0].parentNode) tabs[0].parentNode.appendChild(live);
  } catch (error) { live = null; }

  var select = function (genre, scroll) {
    var shown = 0;
    var i;
    for (i = 0; i < cards.length; i++) {
      var card = cards[i];
      var match = genre === "all" || card.getAttribute("data-genre") === genre;
      card.hidden = !match;
      if (match) shown++;
    }
    for (i = 0; i < tabs.length; i++) {
      var on = tabs[i].getAttribute("data-genre-filter") === genre;
      tabs[i].setAttribute("aria-selected", on ? "true" : "false");
    }
    for (i = 0; i < blocks.length; i++) {
      var block = blocks[i];
      var inside = block.querySelectorAll("[data-genre-card]");
      var left = 0;
      for (var j = 0; j < inside.length; j++) if (!inside[j].hidden) left++;
      block.hidden = left === 0;
    }
    var blocksWrap = document.querySelector("[data-genre-blocks]");
    if (blocksWrap && blocksWrap.setAttribute) {
      if (genre === "all") {
        if (blocksWrap.removeAttribute) blocksWrap.removeAttribute("data-fold-filtered");
      } else {
        blocksWrap.setAttribute("data-fold-filtered", "true");
      }
    }
    var foldBar = document.querySelector('[data-fold-bar="games"]');
    if (foldBar) foldBar.hidden = (genre !== "all");
    if (live) {
      var label = genre;
      for (var k = 0; k < tabs.length; k++) {
        if (tabs[k].getAttribute("data-genre-filter") === genre) {
          label = (tabs[k].textContent || genre).replace(/\s*\d+\s*$/, "").trim();
          if (scroll && tabs[k].scrollIntoView) {
            try { tabs[k].scrollIntoView({ block: "nearest", inline: "nearest" }); } catch (e) {}
          }
        }
      }
      live.textContent = label + " · " + shown;
    }
    return shown;
  };

  var apply = function (genre, remember) {
    select(genre, !!remember);
    if (!remember) return;
    try {
      var url = new URL(window.location.href);
      if (genre === "all") url.searchParams.delete("genre");
      else url.searchParams.set("genre", genre);
      window.history.replaceState(null, "", url.pathname + url.search + url.hash);
    } catch (error) {
      /* 주소를 못 바꿔도 필터는 그대로 동작합니다. */
    }
  };

  var valid = function (genre) {
    for (var i = 0; i < tabs.length; i++) {
      if (tabs[i].getAttribute("data-genre-filter") === genre) return true;
    }
    return false;
  };

  for (var i = 0; i < tabs.length; i++) {
    (function (tab) {
      tab.addEventListener("click", function () {
        apply(tab.getAttribute("data-genre-filter") || "all", true);
      });
    })(tabs[i]);
  }

  /* 070-A 정렬·보기 — Steam 라이브러리식. 장르 묶음 안에서만 순서를 바꾸고,
     선택은 이 브라우저에만 남습니다(nexa:hub-sort:v1 / nexa:hub-view:v1). */
  var SORT_KEY = "nexa:hub-sort:v1";
  var VIEW_KEY = "nexa:hub-view:v1";
  for (var ci = 0; ci < cards.length; ci++) {
    if (cards[ci].setAttribute) cards[ci].setAttribute("data-sort-idx", String(ci));
  }
  function cardVal(card, key) {
    return (card.getAttribute && card.getAttribute(key)) || "";
  }
  function compareCards(a, b, mode) {
    if (mode === "fresh") {
      var da = cardVal(a, "data-updated"), db = cardVal(b, "data-updated");
      if (da !== db) return da < db ? 1 : -1; /* 날짜 없는 카드는 뒤로 */
    } else if (mode === "name") {
      var na = cardVal(a, "data-name"), nb = cardVal(b, "data-name");
      if (na !== nb) return na < nb ? -1 : 1;
    }
    return Number(cardVal(a, "data-sort-idx") || 0) - Number(cardVal(b, "data-sort-idx") || 0);
  }
  function sortCards(mode) {
    for (var bi = 0; bi < blocks.length; bi++) {
      var grid = blocks[bi].querySelector ? blocks[bi].querySelector(".game-grid") : null;
      if (!grid || !grid.appendChild) continue;
      var inside = Array.prototype.slice.call(blocks[bi].querySelectorAll("[data-genre-card]"));
      inside.sort(function (a, b) { return compareCards(a, b, mode); });
      inside.forEach(function (card) { grid.appendChild(card); });
    }
  }
  function stored(key, fallback) {
    try {
      var v = window.localStorage.getItem(key);
      return v || fallback;
    } catch (error) { return fallback; }
  }
  function store(key, value) {
    try { window.localStorage.setItem(key, value); } catch (error) {}
  }
  var sortBtns = document.querySelectorAll("[data-game-sort]");
  var viewBtns = document.querySelectorAll("[data-game-view]");
  function press(btns, attr, value) {
    for (var i = 0; i < btns.length; i++) {
      btns[i].setAttribute("aria-pressed",
        btns[i].getAttribute(attr) === value ? "true" : "false");
    }
  }
  function applySort(mode) {
    if (["default", "fresh", "name"].indexOf(mode) === -1) mode = "default";
    sortCards(mode);
    press(sortBtns, "data-game-sort", mode);
    store(SORT_KEY, mode);
  }
  function applyView(view) {
    if (view !== "list") view = "grid";
    var wrap = document.querySelector("[data-genre-blocks]");
    if (wrap && wrap.classList) wrap.classList.toggle("is-list-view", view === "list");
    press(viewBtns, "data-game-view", view);
    store(VIEW_KEY, view);
  }
  for (var si = 0; si < sortBtns.length; si++) {
    (function (btn) {
      btn.addEventListener("click", function () {
        applySort(btn.getAttribute("data-game-sort") || "default");
      });
    })(sortBtns[si]);
  }
  for (var vi = 0; vi < viewBtns.length; vi++) {
    (function (btn) {
      btn.addEventListener("click", function () {
        applyView(btn.getAttribute("data-game-view") || "grid");
      });
    })(viewBtns[vi]);
  }
  /* 장르 탭 ←→ 이동 (role=tab 키보드 규약) */
  for (var ti = 0; ti < tabs.length; ti++) {
    (function (tab, index) {
      tab.addEventListener("keydown", function (event) {
        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
        event.preventDefault();
        var next = (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
        apply(tabs[next].getAttribute("data-genre-filter") || "all", true);
        if (tabs[next].focus) tabs[next].focus();
      });
    })(tabs[ti], ti);
  }
  applySort(stored(SORT_KEY, "default"));
  applyView(stored(VIEW_KEY, "grid"));
  window.__NEXAGENRE__ = { compareCards: compareCards };

  var initial = "all";
  try {
    var asked = new URLSearchParams(window.location.search).get("genre");
    if (asked && valid(asked)) initial = asked;
  } catch (error) {
    /* URLSearchParams 가 없는 환경이면 전체로 시작합니다. */
  }
  apply(initial, false);
})();
