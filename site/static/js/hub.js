/* NEXA — 허브 개인화 (의존성 없음)
   1) 게임 카드의 ★로 '내 즐겨찾기'를 localStorage 에 쌓고 게임 목록 위에 커버 카드로 보여 줍니다.
   2) site/extra/ 허브가 chrome.js 로 남긴 '최근 방문'도 같은 모양의 카드로 이어 붙입니다.
      (지금 홈에 카드가 없는 옛 slug 는 표시하지 않지만 저장값은 지우지 않습니다)
   3) 관심 게임(즐겨찾기·최근 방문)이 하나도 없으면 인기 게임 피처드(#popular 의 카드 그리드)를
      홈 상단 [data-mine-fallback-slot] 로 옮겨 와 빈 화면이 되지 않게 합니다.
   4) 오른쪽 퀵 패널의 '나머지 N개 더 보기'를 폅니다.
   저장 키: nexa:favs:v1, nexa:visited:v1 (모두 이 브라우저에만 남습니다) */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var VISIT_KEY = "nexa:visited:v1";
  var MAX_FAVS = 12;
  var MAX_RECENT = 6;

  function read(key) {
    try {
      var raw = window.localStorage.getItem(key);
      var list = raw ? JSON.parse(raw) : [];
      return Array.isArray(list) ? list : [];
    } catch (error) {
      return [];
    }
  }

  function write(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch (error) {}
  }

  /* 같은 문서의 다른 스크립트(onboarding.js·today.js)와 다른 탭(/my/·/feed/ 등)에
     즐겨찾기가 바뀌었음을 알립니다 — 저장 키는 nexa:favs:v1 그대로입니다. */
  function announce() {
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
      if (window && typeof window.dispatchEvent === "function") window.dispatchEvent(event);
    } catch (error) {}
    try {
      if (window && typeof window.dispatchEvent === "function") window.dispatchEvent(new Event("nexa:favs"));
    } catch (error) {}
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  /* ---- 페이지에 있는 게임 카드·즐겨찾기 버튼에서 현재 언어의 이름·링크·색·이미지를 읽어 옵니다 ---- */
  function cardIndex() {
    var map = {};
    Array.prototype.forEach.call(document.querySelectorAll("[data-fav-toggle]"), function (button) {
      var slug = button.getAttribute("data-fav-toggle");
      if (!slug || map[slug]) return;
      map[slug] = {
        slug: slug,
        name: (button.getAttribute("data-fav-name") || "").trim(),
        url: (button.getAttribute("data-fav-url") || "").trim(),
        color: (button.getAttribute("data-fav-color") || "").trim(),
        img: (button.getAttribute("data-fav-img") || "").trim(),
        feat: (button.getAttribute("data-fav-feat") || "").trim()
      };
    });
    Array.prototype.forEach.call(document.querySelectorAll("[data-slug]"), function (card) {
      var slug = card.getAttribute("data-slug");
      if (!slug) return;
      var link = card.querySelector("a.game-card-main");
      var nameEl = card.querySelector(".game-card-name");
      var img = card.querySelector(".game-card-cover img");
      var summaryEl = card.querySelector(".game-card-summary");
      var existing = map[slug] || { slug: slug, name: "", url: "", color: "", img: "", feat: "" };
      if (!existing.name && nameEl) {
        existing.name = ((nameEl.childNodes && nameEl.childNodes[0] && nameEl.childNodes[0].textContent) || nameEl.textContent || "").trim();
      }
      if (!existing.url && link) existing.url = (link.getAttribute("href") || "").trim();
      if (!existing.color && card.style && card.style.getPropertyValue) {
        existing.color = (card.style.getPropertyValue("--card-accent") || "").trim();
      }
      if (!existing.img && img) existing.img = (img.getAttribute("src") || "").trim();
      /* 피처드 카드가 아닌 게임은 한 줄 소개(.game-card-summary)를 카드 부제로 씁니다. */
      if (!existing.feat && summaryEl) existing.feat = (summaryEl.textContent || "").trim();
      map[slug] = existing;
    });
    return map;
  }

  var cards = cardIndex();

  /* ---- 즐겨찾기 ---- */
  function favorites() {
    return read(FAV_KEY).filter(function (item) { return item && item.slug; });
  }

  function isFav(slug) {
    return favorites().some(function (item) { return item.slug === slug; });
  }

  function syncButtons() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-fav-toggle]"), function (button) {
      var slug = button.getAttribute("data-fav-toggle");
      var on = isFav(slug);
      var label = on ? (button.getAttribute("data-fav-label-on") || button.getAttribute("data-fav-label"))
                     : button.getAttribute("data-fav-label");
      button.setAttribute("aria-pressed", on ? "true" : "false");
      button.classList.toggle("is-on", on);
      if (label) {
        button.setAttribute("aria-label", label);
        button.setAttribute("title", label);
      }
    });
  }

  function toggle(slug) {
    var list = favorites();
    var exists = list.some(function (item) { return item.slug === slug; });
    var button = document.querySelector('[data-fav-toggle="' + slug + '"]');
    if (exists) {
      list = list.filter(function (item) { return item.slug !== slug; });
    } else {
      var card = cards[slug] || {};
      list.push({
        slug: slug,
        name: button ? button.getAttribute("data-fav-name") : card.name,
        url: button ? button.getAttribute("data-fav-url") : card.url,
        color: button ? button.getAttribute("data-fav-color") : card.color,
        img: button ? button.getAttribute("data-fav-img") : card.img
      });
      list = list.slice(-MAX_FAVS);
    }
    write(FAV_KEY, list);
    syncButtons();
    renderFavorites();
    popStar(button);
    announce();
  }

  /* ★을 누를 때 한 번 톡 튀는 애니메이션 (style.css 의 nx-fav-pop) */
  function popStar(button) {
    if (!button || !button.classList) return;
    button.classList.remove("is-pop");
    button.classList.add("is-pop");
    if (typeof setTimeout !== "function") return;
    setTimeout(function () {
      try { button.classList.remove("is-pop"); } catch (error) {}
    }, 520);
  }

  function chip(item, removeAttr, asCard, removeAriaTpl) {
    var li = el("li", asCard ? "personal-item personal-item--card" : "personal-item");
    /* 카드 상단 강조선(--card-accent) — 피처드 카드(.pop-card)와 같은 색 언어. */
    if (asCard && item.color && li.style && li.style.setProperty) li.style.setProperty("--card-accent", item.color);
    /* 클래스 이름에 '-link' 를 쓰지 않습니다: nexa-chrome.css 의 모바일 터치 규칙이
       a[class*="-link"] 를 inline-flex 로 바꿔 커버 카드 배치를 무너뜨리기 때문입니다. */
    var link = el("a", asCard ? "personal-card-main" : "personal-link");
    link.href = item.url || "#";
    if (asCard) {
      var cover = el("span", "personal-cover");
      cover.setAttribute("data-cover-slot", item.slug || "");
      cover.setAttribute("data-cover-name", item.name || "");
      if (item.color && cover.style && cover.style.setProperty) cover.style.setProperty("--cover-accent", item.color);
      if (item.img) {
        /* 018-B: 대표 이미지 커버 슬롯 — 실패해도 같은 박스의 대체 타일이 남는다. */
        var fb = el("span", "cover-fallback");
        fb.setAttribute("aria-hidden", "true");
        fb.appendChild(el("span", "cover-fallback-mark", (item.name || item.slug || "?").slice(0, 1).toUpperCase()));
        cover.appendChild(fb);
        var img = el("img", "");
        img.src = item.img;
        img.alt = "";
        img.width = 720;
        img.height = 405;
        img.loading = "lazy";
        img.decoding = "async";
        img.addEventListener("error", function () {
          if (window.NXS && typeof window.NXS.coverFail === "function") window.NXS.coverFail(this);
          else if (this.style) this.style.display = "none";
        });
        cover.appendChild(img);
      } else {
        if (cover.style) cover.style.background = item.color || "var(--accent)";
        cover.appendChild(el("span", "personal-cover-mark", (item.name || item.slug || "?").slice(0, 1).toUpperCase()));
      }
      if (item.badge) cover.appendChild(el("span", "personal-badge", item.badge));
      link.appendChild(cover);
      var meta = el("span", "personal-card-meta");
      meta.appendChild(el("span", "personal-name", item.name || item.slug));
      if (item.feat) meta.appendChild(el("small", "personal-feat", item.feat));
      link.appendChild(meta);
    } else {
      var dot = el("span", "personal-dot");
      dot.style.background = item.color || "var(--accent)";
      link.appendChild(dot);
      link.appendChild(el("span", "personal-name", item.name || item.slug));
    }
    li.appendChild(link);
    if (removeAttr) {
      var remove = el("button", "personal-remove", "×");
      remove.type = "button";
      remove.setAttribute(removeAttr, item.slug);
      var labelName = item.name || item.slug;
      var aria = removeAriaTpl ? removeAriaTpl.replace("{name}", labelName) : (labelName + " ✕");
      remove.setAttribute("aria-label", aria);
      remove.setAttribute("title", aria);
      li.appendChild(remove);
    }
    return li;
  }

  /* ---- 제거 실행 취소(Undo) 토스트 ---- */
  var undoState = null;
  var undoTimer = null;

  function hideUndo() {
    var toast = document.querySelector("[data-fav-undo-toast]");
    if (toast) toast.hidden = true;
    undoState = null;
    if (undoTimer && typeof clearTimeout === "function") {
      clearTimeout(undoTimer);
      undoTimer = null;
    }
  }

  function showUndo(prevList, removedName) {
    var toast = document.querySelector("[data-fav-undo-toast]");
    var textEl = document.querySelector("[data-fav-undo-text]");
    var personal = document.querySelector("[data-hub-personal]");
    if (!toast || !textEl) return;
    undoState = Array.isArray(prevList) ? prevList.slice(0) : null;
    if (!undoState) return;
    var msg;
    if (removedName) {
      var tpl = (personal && personal.getAttribute && personal.getAttribute("data-label-removed")) || "{name}";
      msg = tpl.replace("{name}", removedName);
    } else {
      msg = (personal && personal.getAttribute && personal.getAttribute("data-label-cleared")) || "";
    }
    textEl.textContent = msg;
    toast.hidden = false;
    if (undoTimer && typeof clearTimeout === "function") clearTimeout(undoTimer);
    if (typeof setTimeout === "function") {
      undoTimer = setTimeout(function () { hideUndo(); }, 6000);
    }
  }

  function restoreUndo() {
    if (!undoState) return;
    var restored = undoState.slice(0);
    hideUndo();
    write(FAV_KEY, restored);
    syncButtons();
    renderFavorites();
    announce();
  }

  /* 즐겨찾기한 게임 카드는 홈 그리드에서도 살짝 강조합니다(#07 개인화). */
  function markCards() {
    var mine = {};
    favorites().forEach(function (item) { mine[item.slug] = true; });
    Array.prototype.forEach.call(document.querySelectorAll("[data-slug]"), function (card) {
      var slug = card.getAttribute ? card.getAttribute("data-slug") : "";
      if (!slug || !card.classList) return;
      card.classList.toggle("is-mine", !!mine[slug]);
    });
  }

  /* 최근 방문에서 보여 줄 항목 — 즐겨찾기에 이미 담긴 게임과 지금 홈에 카드가 없는 옛 slug 는 뺍니다.
     (저장된 nexa:visited:v1 값 자체는 건드리지 않습니다) */
  function recentItems() {
    var mine = {};
    favorites().forEach(function (item) { if (item && item.slug) mine[item.slug] = true; });
    return read(VISIT_KEY).filter(function (item) {
      if (!item || !item.slug || !item.url) return false;
      if (mine[item.slug]) return false;
      if (!cards[item.slug]) return false;
      return true;
    }).slice(0, MAX_RECENT);
  }

  /* 인기 게임 카드 그리드(.pop-grid)는 평소 #popular 안에 있고, 관심 게임이 하나도 없을 때만
     홈 상단 [data-mine-fallback-slot] 로 옮겨집니다 — 어느 자리에 있든 찾을 수 있게 둘 다 봅니다. */
  function popularGrid(section) {
    var grid = section.querySelector ? section.querySelector(".pop-grid") : null;
    if (grid) return grid;
    var slot = document.querySelector("[data-mine-fallback-slot]");
    return slot && slot.querySelector ? slot.querySelector(".pop-grid") : null;
  }

  /* 재방문자('내 게임' 보유)는 '다른 게임 탐색'(#popular)에서 이미 등록된 게임을 중복 노출하지 않습니다.
     모든 추천 게임이 이미 등록되어 남은 카드가 없으면 빈 섹션을 깔끔히 접고, #games 전체 목록은 항상 유지합니다.
     관심 게임이 하나도 없는 신규 방문자에게는 인기 게임 피처드 그리드를 #my-games 안의
     [data-mine-fallback-slot] 으로 옮겨 와 홈 상단을 채웁니다(같은 카드라 중복 노출 없음). */
  function syncPopularSection() {
    var section = document.querySelector("#popular");
    if (!section) return;
    var favs = favorites();
    var mine = {};
    favs.forEach(function (item) { mine[item.slug] = true; });
    var fallback = document.querySelector("[data-mine-fallback]");
    var fallbackSlot = document.querySelector("[data-mine-fallback-slot]");
    var returning = favs.length > 0 || recentItems().length > 0;
    var grid = popularGrid(section);
    var popSlot = (section.querySelector && section.querySelector("[data-pop-grid-slot]")) || section;
    if (!returning) {
      /* 관심 게임 0개: 인기 게임 그리드를 홈 상단 대체 자리로 옮기고 #popular 는 접습니다. */
      if (grid && fallbackSlot && typeof fallbackSlot.appendChild === "function") fallbackSlot.appendChild(grid);
      section.hidden = true;
      if (fallback) fallback.hidden = false;
      return;
    }
    /* 재방문자: 그리드를 먼저 #popular 자리로 되돌린 뒤, 즐겨찾기와 겹치는 카드를 숨깁니다. */
    if (grid && popSlot && grid.parentNode !== popSlot && typeof popSlot.appendChild === "function") popSlot.appendChild(grid);
    if (fallback) fallback.hidden = true;
    var items = section.querySelectorAll(".pop-item");
    var visibleCount = 0;
    Array.prototype.forEach.call(items, function (li) {
      var card = li.querySelector ? li.querySelector("[data-pop-slug]") : null;
      var slug = card && card.getAttribute ? card.getAttribute("data-pop-slug") : "";
      var hide = !!(favs.length > 0 && slug && mine[slug]);
      li.hidden = hide;
      if (!hide) visibleCount += 1;
    });
    section.hidden = (favs.length > 0 && visibleCount === 0);
  }

  function syncPersonalVisibility() {
    var section = document.querySelector("[data-my-section]");
    var personal = document.querySelector("[data-hub-personal]");
    var flow = document.querySelector("[data-hub-flow]");
    var popTitle = document.querySelector("[data-popular-title]");
    var fallback = document.querySelector("[data-mine-fallback]");
    var hasFavs = favorites().length > 0;
    var hasRecents = recentItems().length > 0;
    var returning = hasFavs || hasRecents;
    /* 대체 카드(인기 게임)가 있으면 빈 상태에서도 개인화 영역을 접지 않습니다. */
    if (personal) personal.hidden = fallback ? false : !returning;
    if (fallback) fallback.hidden = returning;
    if (section && section.setAttribute) {
      section.setAttribute("data-has-personal", returning ? "true" : "false");
    }
    if (flow && flow.setAttribute) {
      flow.setAttribute("data-hub-flow", returning ? "returning" : "new");
    }
    if (popTitle && popTitle.getAttribute) {
      var nextTitle = popTitle.getAttribute(returning ? "data-title-returning" : "data-title-new");
      if (nextTitle) popTitle.textContent = nextTitle;
    }
    syncPopularSection();
  }

  function renderFavorites() {
    markCards();
    var list = document.querySelector("[data-fav-list]");
    var empty = document.querySelector("[data-fav-empty]");
    var count = document.querySelector("[data-fav-count]");
    var clearBtn = document.querySelector("[data-fav-clear]");
    var favBlock = document.querySelector("[data-fav-block]");
    var personal = document.querySelector("[data-hub-personal]");
    var removeAriaTpl = (personal && personal.getAttribute && personal.getAttribute("data-label-remove-aria")) || "";
    if (!list) return;
    var items = favorites();
    var asCards = !!(list.className && String(list.className).indexOf("personal-list--cards") >= 0);
    list.innerHTML = "";
    items.forEach(function (item) {
      var card = cards[item.slug] || {};
      list.appendChild(chip({
        slug: item.slug,
        name: card.name || item.name || item.slug,
        url: card.url || item.url || "#",
        color: card.color || item.color || "",
        img: card.img || item.img || "",
        feat: card.feat || item.feat || ""
      }, "data-fav-remove", asCards, removeAriaTpl));
    });
    if (empty) empty.hidden = items.length > 0;
    if (count) {
      count.textContent = String(items.length);
      count.hidden = items.length === 0;
    }
    if (clearBtn) clearBtn.hidden = items.length === 0;
    if (favBlock) favBlock.hidden = items.length === 0;
    list.hidden = items.length === 0;
    renderRecent();
    syncPersonalVisibility();
  }

  /* ---- 최근 방문 (chrome.js 가 남긴 기록 · 이미 '내 게임'에 담긴 항목·옛 slug 는 제외) ---- */
  function renderRecent() {
    var block = document.querySelector("[data-recent-block]");
    var list = document.querySelector("[data-recent-list]");
    if (!block || !list) return;
    var items = recentItems();
    var asCards = !!(list.className && String(list.className).indexOf("personal-list--cards") >= 0);
    var badge = (list.getAttribute && list.getAttribute("data-label-recent-badge")) || "";
    list.innerHTML = "";
    items.forEach(function (item) {
      var card = cards[item.slug] || {};
      list.appendChild(chip({
        slug: item.slug,
        name: card.name || item.title || item.slug,
        url: item.url || card.url || "#",
        color: card.color || item.color || "",
        img: card.img || "",
        feat: card.feat || "",
        badge: asCards ? badge : ""
      }, "", asCards, ""));
    });
    block.hidden = items.length === 0;
    syncPersonalVisibility();
  }

  /* ---- 이벤트 ---- */
  document.addEventListener("click", function (event) {
    var node = event.target;
    while (node && node !== document.body && node.tagName !== "BUTTON") node = node.parentNode;
    if (!node || node.tagName !== "BUTTON") return;
    if (node.hasAttribute("data-fav-toggle")) {
      event.preventDefault();
      if (typeof event.stopPropagation === "function") event.stopPropagation();
      toggle(node.getAttribute("data-fav-toggle"));
      return;
    }
    if (node.hasAttribute("data-fav-remove")) {
      event.preventDefault();
      if (typeof event.stopPropagation === "function") event.stopPropagation();
      var slug = node.getAttribute("data-fav-remove");
      var prev = favorites();
      var target = prev.filter(function (item) { return item.slug === slug; })[0];
      var card = cards[slug] || {};
      var label = (card && card.name) || (target && target.name) || slug;
      write(FAV_KEY, prev.filter(function (item) { return item.slug !== slug; }));
      syncButtons();
      renderFavorites();
      announce();
      showUndo(prev, label);
      return;
    }
    if (node.hasAttribute("data-fav-undo-btn")) {
      event.preventDefault();
      restoreUndo();
      return;
    }
    if (node.hasAttribute("data-fav-clear")) {
      event.preventDefault();
      var prevAll = favorites();
      if (!prevAll.length) return;
      write(FAV_KEY, []);
      syncButtons();
      renderFavorites();
      announce();
      showUndo(prevAll, "");
      return;
    }
    if (node.hasAttribute("data-recent-clear")) {
      write(VISIT_KEY, []);
      renderRecent();
    }
  });

  /* ---- 퀵 패널 펼치기 ---- */
  var expand = document.querySelector("[data-quick-expand]");
  if (expand) {
    expand.addEventListener("click", function () {
      var open = expand.getAttribute("aria-expanded") !== "true";
      expand.setAttribute("aria-expanded", open ? "true" : "false");
      Array.prototype.forEach.call(document.querySelectorAll(".hub-quick-list li.is-extra"), function (li) {
        li.hidden = !open;
      });
      expand.innerHTML = (open ? expand.getAttribute("data-less") : expand.getAttribute("data-more")) +
        '<span aria-hidden="true">▾</span>';
    });
  }

  /* ---- 긴 섹션 점진적 펼치기(더 보기) — HTML/SEO 구조는 보존하고 화면 길이만 정리합니다 ---- */
  function initSectionFolds() {
    Array.prototype.forEach.call(document.querySelectorAll("[data-fold-wrap]"), function (wrap) {
      var id = wrap.getAttribute("data-fold-wrap");
      var limit = parseInt(wrap.getAttribute("data-fold-limit") || "0", 10);
      if (!id || !limit || !wrap.children || wrap.children.length <= limit) return;
      wrap.setAttribute("data-fold-state", "collapsed");
      var bar = document.querySelector('[data-fold-bar="' + id + '"]');
      var btn = document.querySelector('[data-fold-toggle="' + id + '"]');
      if (bar) bar.hidden = false;
      if (btn) {
        btn.hidden = false;
        btn.addEventListener("click", function () {
          var expanded = wrap.getAttribute("data-fold-state") === "expanded";
          var next = expanded ? "collapsed" : "expanded";
          wrap.setAttribute("data-fold-state", next);
          btn.setAttribute("aria-expanded", next === "expanded" ? "true" : "false");
          var label = next === "expanded" ? (btn.getAttribute("data-less") || "") : (btn.getAttribute("data-more") || "");
          var arrow = next === "expanded" ? "▴" : "▾";
          btn.innerHTML = label + ' <span aria-hidden="true">' + arrow + "</span>";
        });
      }
    });
  }
  initSectionFolds();

  syncButtons();
  renderFavorites();
  renderRecent();

  /* 온보딩·다른 탭에서 즐겨찾기가 바뀌면 별표와 목록을 다시 맞춥니다. */
  function resync(event) {
    if (event && event.key && event.key !== FAV_KEY) return;
    syncButtons();
    renderFavorites();
  }
  try {
    if (window && typeof window.addEventListener === "function") {
      window.addEventListener("storage", resync);
      window.addEventListener("nexa:favs", resync);
    }
  } catch (error) {}

  window.__NEXAHUB__ = { syncPopularSection: syncPopularSection, restoreUndo: restoreUndo };
})();
