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

  /* 071-A '★ 내 게임만' — Steam 라이브러리 필터식. 즐겨찾기(nexa:favs:v1)와
      장르 탭을 AND 로 결합합니다. 즐겨찾기가 없으면 버튼 자체를 숨깁니다. */
  var MINE_KEY = "nexa:hub-mine:v1";
  var mineOn = false;
  var currentGenre = "all";
  var currentState = "all"; /* 073-A 상태 필터(Steam 스토어식): all|live|upcoming */

  /* 074-E: 즐겨찾기(★)한 게임을 항상 그리드 맨 앞으로 — 나머지는 원래 순서(data-sort-idx). */
  function favoriteFirst() {
    var wrap = document.querySelector("[data-genre-blocks]");
    if (!wrap || !wrap.appendChild) return;
    var favs = favSlugs().set;
    var ordered = Array.prototype.slice.call(cards);
    ordered.sort(function (a, b) {
      var fa = favs[a.getAttribute("data-slug") || ""] ? 0 : 1;
      var fb = favs[b.getAttribute("data-slug") || ""] ? 0 : 1;
      if (fa !== fb) return fa - fb;
      return Number(a.getAttribute("data-sort-idx") || 0) - Number(b.getAttribute("data-sort-idx") || 0);
    });
    ordered.forEach(function (card) { wrap.appendChild(card); });
  }

  /* 072-A 보이는 결과 개수 + 필터 초기화 — Steam 라이브러리식. 장르/내 게임
     어느 쪽이든 걸려 있을 때만 초기화 버튼을 보이고, 한 번에 둘 다 풉니다. */
  var countEl = document.querySelector("[data-game-count]");
  var resetBtn = document.querySelector("[data-game-reset]");
  function shouldShowReset(genre, mine, state) {
    return genre !== "all" || !!mine || (!!state && state !== "all");
  }
  function stateMatch(cardState, wanted) {
    return !wanted || wanted === "all" || cardState === wanted;
  }
  function countLabel(tplText, n) {
    return String(tplText || "{n}").replace("{n}", String(n));
  }
  function syncCountReset(shown) {
    if (countEl) {
      countEl.textContent = countLabel(countEl.getAttribute("data-count-tpl"), shown);
    }
    if (resetBtn) resetBtn.hidden = !shouldShowReset(currentGenre, mineOn, currentState);
  }
  var favSlugs = function () {
    var set = {}, count = 0;
    try {
      var list = JSON.parse(window.localStorage.getItem("nexa:favs:v1") || "[]");
      (Array.isArray(list) ? list : []).forEach(function (item) {
        var slug = typeof item === "string" ? item : (item && item.slug);
        if (slug && !set[slug]) { set[slug] = true; count++; }
      });
    } catch (error) {}
    return { set: set, count: count };
  };

  var select = function (genre) {
    currentGenre = genre;
    var favs = mineOn ? favSlugs().set : null;
    var shown = 0;
    var i;
    for (i = 0; i < cards.length; i++) {
      var card = cards[i];
      var match = genre === "all" || card.getAttribute("data-genre") === genre ||
        (genre === "upcoming" && card.getAttribute("data-state") === "upcoming");
      if (match) match = stateMatch(card.getAttribute("data-state") || "", currentState);
      if (match && favs) match = !!favs[card.getAttribute("data-slug") || ""];
      card.hidden = !match;
      if (match) shown++;
    }
    var mineEmpty = document.querySelector("[data-game-mine-empty]");
    if (mineEmpty) mineEmpty.hidden = !(mineOn && shown === 0);
    var gameEmpty = document.querySelector("[data-game-empty]");
    if (gameEmpty) gameEmpty.hidden = !(shown === 0 && !mineOn);
    syncCountReset(shown);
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
    var filtered = genre !== "all" || mineOn || currentState !== "all";
    if (blocksWrap && blocksWrap.setAttribute) {
      if (!filtered) {
        if (blocksWrap.removeAttribute) blocksWrap.removeAttribute("data-fold-filtered");
      } else {
        blocksWrap.setAttribute("data-fold-filtered", "true");
      }
    }
    var foldBar = document.querySelector('[data-fold-bar="games"]');
    if (foldBar) foldBar.hidden = filtered;
    if (live) {
      var label = genre;
      for (var k = 0; k < tabs.length; k++) {
        if (tabs[k].getAttribute("data-genre-filter") === genre) {
          label = (tabs[k].textContent || genre).replace(/\s*\d+\s*$/, "").trim();
          if (tabs[k].scrollIntoView) {
            try { tabs[k].scrollIntoView({ block: "nearest", inline: "nearest" }); } catch (e) {}
          }
        }
      }
      live.textContent = label + " · " + shown;
    }
    return shown;
  };

  var apply = function (genre, remember) {
    select(genre);
    if (!remember) return;
    try {
      var url = new URL(window.location.href);
      if (genre === "all") url.searchParams.delete("genre");
      else url.searchParams.set("genre", genre);
      if (currentState === "all") url.searchParams.delete("state");
      else url.searchParams.set("state", currentState);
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
  favoriteFirst();

  /* 073-A 상태 필터 버튼 — 장르·내 게임과 AND, 주소 ?state= 로 공유 가능. */
  var stateBtns = document.querySelectorAll("[data-game-state]");
  function syncStateBtns() {
    for (var i = 0; i < stateBtns.length; i++) {
      stateBtns[i].setAttribute("aria-pressed",
        stateBtns[i].getAttribute("data-game-state") === currentState ? "true" : "false");
    }
  }
  for (var sbi = 0; sbi < stateBtns.length; sbi++) {
    (function (btn) {
      btn.addEventListener("click", function () {
        var v = btn.getAttribute("data-game-state") || "all";
        currentState = (v === "live" || v === "upcoming") ? v : "all";
        syncStateBtns();
        apply(currentGenre, true);
      });
    })(stateBtns[sbi]);
  }
  var mineBtn = document.querySelector("[data-game-mine]");
  var syncMine = function () {
    var favs = favSlugs();
    if (!favs.count) mineOn = false;
    if (mineBtn) {
      mineBtn.hidden = !favs.count;
      mineBtn.setAttribute("aria-pressed", mineOn ? "true" : "false");
      var countEl = mineBtn.querySelector ? mineBtn.querySelector("[data-game-mine-count]") : null;
      if (countEl) countEl.textContent = favs.count ? String(favs.count) : "";
    }
  };
  mineOn = stored(MINE_KEY, "0") === "1";
  syncMine();
  if (mineBtn && mineBtn.addEventListener) {
    mineBtn.addEventListener("click", function () {
      mineOn = !mineOn;
      store(MINE_KEY, mineOn ? "1" : "0");
      syncMine();
      select(currentGenre);
    });
  }
  /* 072-A 필터 초기화 — 장르 전체 + 내 게임만 해제 + 주소의 ?genre= 제거. */
  if (resetBtn && resetBtn.addEventListener) {
    resetBtn.addEventListener("click", function () {
      mineOn = false;
      currentState = "all";
      syncStateBtns();
      store(MINE_KEY, "0");
      syncMine();
      apply("all", true);
    });
  }
  /* 다른 곳에서 ★를 바꾸면 개수·필터를 바로 맞춥니다(hub.js 가 알림). */
  if (window.addEventListener) {
    window.addEventListener("nexa:favs", function () { syncMine(); favoriteFirst(); select(currentGenre); });
    window.addEventListener("storage", function (event) {
      if (!event || event.key === "nexa:favs:v1") { syncMine(); favoriteFirst(); select(currentGenre); }
    });
  }

  /* 071-A 카드 '최근 업데이트' 배지 — 방문일 기준 7일 이내 갱신만(빌드일 아님). */
  function daysSince(dateStr, now) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(dateStr || ""));
    if (!m) return null;
    var then = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    var today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    return Math.round((today - then) / 86400000);
  }
  function isFresh(dateStr, now) {
    var d = daysSince(dateStr, now || new Date());
    return d !== null && d >= 0 && d <= 7;
  }
  (function markFresh() {
    var wrap = document.querySelector("[data-genre-blocks]");
    var label = wrap && wrap.getAttribute ? wrap.getAttribute("data-label-fresh") : "";
    if (!label || !document.createElement) return;
    var now = new Date();
    for (var fi = 0; fi < cards.length; fi++) {
      if (!isFresh(cards[fi].getAttribute("data-updated"), now)) continue;
      var foot = cards[fi].querySelector ? cards[fi].querySelector(".game-card-foot") : null;
      if (!foot || (foot.querySelector && foot.querySelector(".game-card-fresh"))) continue;
      var badge = document.createElement("span");
      badge.className = "game-card-fresh";
      badge.textContent = label;
      if (foot.insertBefore) foot.insertBefore(badge, foot.firstChild);
      else if (foot.appendChild) foot.appendChild(badge);
    }
  })();
  window.__NEXAGENRE__ = {
    compareCards: compareCards, daysSince: daysSince, isFresh: isFresh,
    shouldShowReset: shouldShowReset, countLabel: countLabel, stateMatch: stateMatch
  };

  var initial = "all";
  try {
    var params = new URLSearchParams(window.location.search);
    var asked = params.get("genre");
    if (asked && valid(asked)) initial = asked;
    var askedState = params.get("state");
    if (askedState === "live" || askedState === "upcoming") currentState = askedState;
    syncStateBtns();
  } catch (error) {
    /* URLSearchParams 가 없는 환경이면 전체로 시작합니다. */
  }
  apply(initial, false);
})();
