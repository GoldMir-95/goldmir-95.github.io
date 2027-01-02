/* NEXA — 허브 개인화 (의존성 없음)
   1) 게임 카드의 ★로 '내 즐겨찾기'를 localStorage 에 쌓고 게임 목록 위에 보여 줍니다.
   2) site/extra/ 허브가 chrome.js 로 남긴 '최근 방문'도 즐겨찾기와 같은 카드로 이어 붙입니다.
   즐겨찾기·최근이 있으면 홈 상단 카드가 먼저, 없으면 개인화 영역을 숨겨 인기 피처드가 첫 카드 줄이 됩니다.
   3) 오른쪽 퀵 패널의 '나머지 N개 더 보기'를 폅니다.
   저장 키: nexa:favs:v1, nexa:visited:v1 (모두 이 브라우저에만 남습니다) */
(function () {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var VISIT_KEY = "nexa:visited:v1";
  var MAX_FAVS = 12;
  var MAX_RECENT = 4; /* 상단 카드 줄 — 최근은 4개까지만 크게 */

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
      var existing = map[slug] || { slug: slug, name: "", url: "", color: "", img: "" };
      if (!existing.name && nameEl) {
        existing.name = ((nameEl.childNodes && nameEl.childNodes[0] && nameEl.childNodes[0].textContent) || nameEl.textContent || "").trim();
      }
      if (!existing.url && link) existing.url = (link.getAttribute("href") || "").trim();
      if (!existing.color && card.style && card.style.getPropertyValue) {
        existing.color = (card.style.getPropertyValue("--card-accent") || "").trim();
      }
      if (!existing.img && img) existing.img = (img.getAttribute("src") || "").trim();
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
    var link = el("a", asCard ? "personal-link personal-link--card" : "personal-link");
    link.href = item.url || "#";
    if (asCard) {
      var cover = el("span", "personal-cover");
      if (item.img) {
        /* 018-B: 대표 이미지 커버 슬롯 — 실패해도 같은 박스의 대체 타일이 남는다. */
        cover.setAttribute("data-cover-slot", item.slug || "");
        cover.setAttribute("data-cover-name", item.name || "");
        if (item.color && cover.style && cover.style.setProperty) cover.style.setProperty("--cover-accent", item.color);
        var fb = el("span", "cover-fallback");
        fb.setAttribute("aria-hidden", "true");
        fb.appendChild(el("span", "cover-fallback-mark", (item.name || item.slug || "?").slice(0, 1).toUpperCase()));
        cover.appendChild(fb);
        var img = el("img", "");
        img.src = item.img;
        img.alt = "";
        img.width = 720;
        img.height = 405;
        img.loading = "eager";
        img.decoding = "async";
        cover.appendChild(img);
      } else {
        cover.style.background = item.color || "var(--accent)";
        cover.appendChild(el("span", "personal-cover-mark", (item.name || item.slug || "?").slice(0, 1).toUpperCase()));
      }
      if (item.badge) cover.appendChild(el("span", "personal-kind", item.badge));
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

  /* 재방문자('내 게임' 보유)는 '다른 게임 탐색'(#popular)에서 이미 등록된 게임을 중복 노출하지 않습니다.
     모든 추천 게임이 이미 등록되어 남은 카드가 없으면 빈 섹션을 깔끔히 접고, #games 전체 목록은 항상 유지합니다. */
  function syncPopularSection() {
    var section = document.querySelector("#popular");
    if (!section) return;
    var favs = favorites();
    var mine = {};
    favs.forEach(function (item) { mine[item.slug] = true; });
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
    var hasFavs = favorites().length > 0;
    var hasRecents = read(VISIT_KEY).some(function (item) { return item && item.slug && item.url; });
    var returning = hasFavs || hasRecents;
    if (personal) personal.hidden = !returning;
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

  /* 104-B: 홈 최상단 '내 고정 게임' — 즐겨찾기(nexa:favs:v1) 있을 때만 섹션 표시.
     카드 정보는 홈 게임 카드(cardIndex)에서 현재 언어로 읽고, 없으면 저장값을 씁니다. */
  function renderPinned() {
    var section = document.querySelector("[data-pinned-section]");
    var list = document.querySelector("[data-pinned-list]");
    if (!section || !list) return;
    var items = favorites();
    list.innerHTML = "";
    items.forEach(function (item) {
      var card = cards[item.slug] || {};
      var name = card.name || item.name || item.slug;
      var li = el("li", "nh-pinned-item");
      var link = el("a", "nh-pinned-link");
      link.href = card.url || item.url || "#";
      var imgSrc = card.img || item.img || "";
      if (imgSrc) {
        var img = el("img", "nh-pinned-img");
        img.src = imgSrc; img.alt = ""; img.loading = "lazy"; img.decoding = "async";
        link.appendChild(img);
      }
      link.appendChild(el("span", "nh-pinned-name", name));
      li.appendChild(link);
      var remove = el("button", "nh-pinned-remove", "×");
      remove.type = "button";
      remove.setAttribute("data-fav-remove", item.slug);
      /* 117-B: "이름 ×" 대신 제거 동작을 읽어 주는 라벨(i18n 템플릿) */
      var removeTpl = section.getAttribute("data-label-remove-aria") || "";
      var removeLabel = removeTpl ? removeTpl.replace("{name}", name) : (name + " ×");
      remove.setAttribute("aria-label", removeLabel);
      remove.setAttribute("title", removeLabel);
      li.appendChild(remove);
      list.appendChild(li);
    });
    section.hidden = items.length === 0;
  }

  function renderFavorites() {
    markCards();
    renderPinned();
    var list = document.querySelector("[data-fav-list]");
    var empty = document.querySelector("[data-fav-empty]");
    var count = document.querySelector("[data-fav-count]");
    var clearBtn = document.querySelector("[data-fav-clear]");
    var favBlock = document.querySelector("[data-fav-block]");
    var personal = document.querySelector("[data-hub-personal]");
    var removeAriaTpl = (personal && personal.getAttribute && personal.getAttribute("data-label-remove-aria")) || "";
    /* 074-E: 별도 '내 게임' 목록이 없는 홈에서도 카드 강조(is-mine)와 정렬 알림은 계속 돕니다. */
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
        feat: card.feat || item.feat || "",
        badge: (personal && personal.getAttribute && personal.getAttribute("data-label-fav-badge")) || ""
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

  /* ---- 최근 방문 (chrome.js 가 남긴 기록 · 이미 '내 게임'에 담긴 항목은 중복 제외) ---- */
  function renderRecent() {
    var block = document.querySelector("[data-recent-block]");
    var list = document.querySelector("[data-recent-list]");
    if (!block || !list) return;
    var mine = {};
    favorites().forEach(function (item) { mine[item.slug] = true; });
    var items = read(VISIT_KEY).filter(function (item) {
      return item && item.slug && item.url && !mine[item.slug];
    }).slice(0, MAX_RECENT);
    var personal = document.querySelector("[data-hub-personal]");
    list.innerHTML = "";
    items.forEach(function (item) {
      var card = cards[item.slug] || {};
      list.appendChild(chip({
        slug: item.slug,
        name: card.name || item.title || item.slug,
        url: card.url || item.url,
        color: card.color || item.color || "",
        img: card.img || item.img || "",
        feat: card.feat || "",
        badge: (personal && personal.getAttribute && personal.getAttribute("data-label-recent-badge")) || ""
      }, "", true, ""));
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

  /* ---- 069-A 최근 업데이트 상대시간 — 빌드 날짜가 아니라 방문 날짜 기준 ---- */
  function freshRelLabel(days, labels) {
    if (days <= 0) return labels.today;
    if (days === 1) return labels.yesterday;
    return String(labels.days || "{n}").replace("{n}", String(days));
  }
  function syncFresh() {
    var section = document.querySelector("[data-fresh]");
    if (!section) return;
    var labels = {
      today: section.getAttribute("data-label-today") || "",
      yesterday: section.getAttribute("data-label-yesterday") || "",
      days: section.getAttribute("data-label-days") || "{n}"
    };
    var now = new Date();
    var todayUtc = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate());
    Array.prototype.forEach.call(section.querySelectorAll("[data-fresh-date]"), function (node) {
      var parts = String(node.getAttribute("data-fresh-date") || "").split("-");
      if (parts.length !== 3) return;
      var thenUtc = Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
      if (!isFinite(thenUtc)) return;
      var days = Math.round((todayUtc - thenUtc) / 86400000);
      node.textContent = freshRelLabel(days, labels);
      var dot = node.parentNode && node.parentNode.querySelector
        ? node.parentNode.querySelector(".fresh-dot") : null;
      if (dot && dot.classList) {
        dot.classList.toggle("is-today", days <= 0);
        dot.classList.toggle("is-week", days >= 1 && days <= 7);
        dot.classList.toggle("is-old", days > 7);
      }
    });
  }
  syncFresh();

  /* 070-A 최근 업데이트 레일 — 좌우 버튼 + 스크롤 진행바(Steam 캐러셀식).
     넘칠 때만 버튼을 켜고, 끝에서는 해당 방향을 끕니다. */
  function initFreshRail() {
    var section = document.querySelector("[data-fresh]");
    if (!section || !section.querySelector) return;
    var rail = section.querySelector("[data-fresh-rail]");
    var prev = section.querySelector("[data-fresh-prev]");
    var next = section.querySelector("[data-fresh-next]");
    var bar = section.querySelector("[data-fresh-progress]");
    if (!rail || !prev || !next) return;
    function sync() {
      var max = Math.max(0, (rail.scrollWidth || 0) - (rail.clientWidth || 0));
      var left = rail.scrollLeft || 0;
      prev.disabled = left <= 2;
      next.disabled = max <= 2 || left >= max - 2;
      if (bar && bar.style) {
        var ratio = max > 0 ? Math.min(1, Math.max(0.12, (rail.clientWidth || 0) / (rail.scrollWidth || 1))) : 1;
        var pos = max > 0 ? (left / max) * (1 - ratio) : 0;
        bar.style.width = (ratio * 100) + "%";
        bar.style.transform = "translateX(" + (ratio > 0 ? (pos / ratio) * 100 : 0) + "%)";
      }
    }
    function page(dir) {
      var amount = Math.max(220, (rail.clientWidth || 320) * 0.8) * dir;
      if (rail.scrollBy) {
        try { rail.scrollBy({ left: amount, behavior: "smooth" }); return; } catch (error) {}
      }
      rail.scrollLeft = (rail.scrollLeft || 0) + amount;
      sync();
    }
    prev.addEventListener("click", function () { page(-1); });
    next.addEventListener("click", function () { page(1); });
    if (rail.addEventListener) rail.addEventListener("scroll", sync, { passive: true });
    if (typeof window !== "undefined" && window.addEventListener) {
      window.addEventListener("resize", sync);
    }
    sync();
  }
  initFreshRail();

  /* ---- 082: 홈 '리딤 코드' 타일 실시간 미사용 뱃지 ----
     /codes/ · /my/ 와 같은 공용 데이터(NEXA_CODES)와 같은 저장 키를 읽습니다.
     미사용 수 = NEXA_CODES.summarize(used, now, "all", reported).eligible
     (공식 확인 코드 중 사용 완료로 체크하지 않았고 만료되지 않은 수 · /codes/ KPI 와 같은 기준).
     다른 탭에서 사용 체크(nexa:codes:used) · 만료 제보(nexa:codes:reportedExpired)가 바뀌면
     storage 이벤트 · 탭 복귀(pageshow/focus/visibilitychange) 때 즉시 다시 그립니다. */
  var CODES_USED_KEY = "nexa:codes:used";
  var CODES_REPORTED_KEY = "nexa:codes:reportedExpired";

  function syncCodesBadge() {
    var badges = document.querySelectorAll("[data-home-codes-badge]");
    if (!badges.length) return;
    var api = window.NEXA_CODES;
    var count = null;
    if (api && typeof api.summarize === "function") {
      var used = {}, reported = {};
      try {
        used = (typeof api.loadUsed === "function") ? api.loadUsed() : (api.normalizeUsed ? api.normalizeUsed(window.localStorage.getItem(CODES_USED_KEY)) : {});
      } catch (error) { used = {}; }
      try {
        reported = (typeof api.loadReportedExpired === "function") ? api.loadReportedExpired() : {};
      } catch (error) { reported = {}; }
      try {
        var sum = api.summarize(used, new Date(), "all", reported);
        if (sum && typeof sum.eligible === "number") count = sum.eligible;
      } catch (error) { count = null; }
    }
    Array.prototype.forEach.call(badges, function (badge) {
      if (count === null || !isFinite(count)) {
        badge.hidden = true;
        if (badge.removeAttribute) badge.removeAttribute("data-state");
        return;
      }
      var n = Math.max(0, Math.floor(count));
      var zero = n === 0;
      var tpl = badge.getAttribute(zero ? "data-badge-zero" : "data-badge-unused") || "{n}";
      badge.textContent = tpl.replace("{n}", String(n));
      badge.setAttribute("data-unused", String(n));
      badge.setAttribute("data-state", zero ? "zero" : "unused");
      var title = (badge.getAttribute("data-badge-title") || "").replace("{n}", String(n));
      if (title) badge.setAttribute("title", title);
      badge.hidden = false;
    });
  }
  syncCodesBadge();
  try {
    if (window && typeof window.addEventListener === "function") {
      window.addEventListener("storage", function (event) {
        if (event && event.key && event.key !== CODES_USED_KEY && event.key !== CODES_REPORTED_KEY) return;
        syncCodesBadge();
      });
      window.addEventListener("pageshow", syncCodesBadge);
      window.addEventListener("focus", syncCodesBadge);
    }
    document.addEventListener("visibilitychange", function () {
      if (typeof document.hidden !== "undefined" && !document.hidden) syncCodesBadge();
    });
  } catch (error) {}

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

  /* 073-A 섹션 점프 내비 스크롤스파이(Steam 서브내비/YouTube 칩식) —
     지금 보고 있는 섹션 칩만 켜고, 칩 줄 안에서도 보이게 맞춥니다. */
  function initJumpNav() {
    var nav = document.querySelector("[data-hub-jump]");
    if (!nav || !nav.querySelectorAll) return;
    var links = Array.prototype.slice.call(nav.querySelectorAll("[data-jump-link]"));
    if (!links.length) return;
    function setCurrent(id) {
      links.forEach(function (link) {
        var on = link.getAttribute("data-jump-link") === id;
        link.classList.toggle("is-current", on);
        if (on) {
          link.setAttribute("aria-current", "location"); /* 114-B: 도구 칩과 동일 값 */
          if (link.scrollIntoView) {
            try { link.scrollIntoView({ block: "nearest", inline: "nearest" }); } catch (e) {}
          }
        } else if (link.removeAttribute) link.removeAttribute("aria-current");
      });
    }
    if (typeof IntersectionObserver !== "function") return;
    var seen = {};
    var observer = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.target && entry.target.id) seen[entry.target.id] = entry.isIntersecting;
      });
      for (var i = 0; i < links.length; i++) {
        var id = links[i].getAttribute("data-jump-link");
        if (seen[id]) { setCurrent(id); return; }
      }
    }, { rootMargin: "-30% 0px -60% 0px" });
    links.forEach(function (link) {
      var target = document.getElementById(link.getAttribute("data-jump-link"));
      if (target) observer.observe(target);
    });
  }
  initJumpNav();

  window.__NEXAHUB__ = { syncPopularSection: syncPopularSection, restoreUndo: restoreUndo, freshRelLabel: freshRelLabel, syncCodesBadge: syncCodesBadge };
})();

/* ===== 203-B 홈 첫 화면 '1초 복귀' 마감 (+204-B 매일 바뀌는 실데이터) =====
   204-B: 미복사 배지에 가장 가까운 마감 D-day(오늘/내일/D-n, 같은 날 개수 포함)를,
   ★ 고정 게임 배지에 그 게임의 최근 마감 D-day를 함께 표시하고, KST 자정에
   다시 그려 열어 둔 탭에서도 날짜가 바뀌면 D-day가 하루 줄어든다.
   수치는 전부 NEXA_CODES.getEligibleCodes(기존 공용 쿠폰 데이터)에서만 온다.
   기존 동선은 이미 있다: ★ 고정 게임(hub.js renderPinned, 점프바 바로 아래 한 줄) ·
   루틴 스트립(nexa-132b.js, 44px 한 줄 + CLS 예약) · 헤더 미복사 배지(syncCodesBadge).
   델타는 그 스트립을 제자리에서 정확화하는 것뿐이다(새 행·새 키 없음):
   ① 이어하기 슬롯 — nexa:resume:v1(클릭 기록)과 nexa:visited:v1(허브 방문)을 합쳐
      가장 최근 1개만. ★ 고정 게임·도구 루트·홈 자신은 제외(바로 아래 고정줄과 중복 금지).
   ② 미복사 배지 — NEXA_CODES.getEligibleCodes(공식 확인·기한 내·미사용·만료제보 제외,
      /codes/·헤더 배지와 같은 기준) 개수 그대로. 추측 수치 없음.
   ③ 임박(D-7 이내) 미복사 쿠폰 복사 칩 최대 2개 — 복사 성공 시 /codes/ 194-B와 같은
      기준으로 nexa:codes:used 에 영속 저장하고 즉시 다시 그린다(복사한 쿠폰은 사라짐).
      기존 스트립은 사용 완료·미검증 쿠폰도 보여 주고 복사가 기록되지 않았다.
   ④ ★ 고정 게임 칩에 그 게임의 미복사 쿠폰 수 배지(0개면 없음).
   다른 탭 변경(storage)·탭 복귀(pageshow/visibilitychange)·즐겨찾기 변경(nexa:favs) 시 갱신. */
(function () {
  "use strict";
  var RESUME_KEY = "nexa:resume:v1";
  var VISIT_KEY = "nexa:visited:v1";
  var FAV_KEY = "nexa:favs:v1";
  var USED_KEY = "nexa:codes:used";
  var REPORTED_KEY = "nexa:codes:reportedExpired";
  var SLUG_TO_CODE = { "silver-palace": "silver", genshin: "genshin", wuwa: "wuwa",
                       starrail: "starrail", pokemon: "pokemon" };
  var lang = String((document.documentElement && document.documentElement.lang) || "ko").slice(0, 2);
  var L = lang === "en"
    ? { cont: "Continue", uncopied: "Uncopied coupons", unit: "", copy: "Copy coupon",
        copied: "Coupon copied", fail: "Copy failed", today: "Ends today",
        tomorrow: "Ends tomorrow", ddayPre: "Ends D-", ddaySuf: "", pinBadge: "coupons" }
    : lang === "zh"
    ? { cont: "继续", uncopied: "未复制优惠券", unit: " 个", copy: "复制优惠券",
        copied: "优惠券已复制", fail: "复制失败", today: "今日截止",
        tomorrow: "明日截止", ddayPre: "D-", ddaySuf: " 截止", pinBadge: "优惠券" }
    : { cont: "이어하기", uncopied: "미복사 쿠폰", unit: "개", copy: "쿠폰 복사",
        copied: "쿠폰 코드 복사됐어요", fail: "복사에 실패했어요", today: "오늘 마감",
        tomorrow: "내일 마감", ddayPre: "D-", ddaySuf: " 마감", pinBadge: "쿠폰" };
  /* 263-B: 쿠폰 칩 게임명 — 데이터 label은 한국어 단일본이라 표시 언어로 교체한다
     (nexa-132b.js gameLabelByKoName 매핑의 쿠폰 게임 부분집합, ko는 원본 그대로). */
  var GAME_NAMES = {
    ko: { genshin: "원신", wuwa: "명조", starrail: "스타레일",
          pokemon: "포켓몬 챔피언스", silver: "실버 팰리스" },
    en: { genshin: "Genshin Impact", wuwa: "Wuthering Waves", starrail: "Honkai: Star Rail",
          pokemon: "Pokémon Champions", silver: "Silver Palace" },
    zh: { genshin: "原神", wuwa: "鳴潮", starrail: "崩壞：星穹鐵道",
          pokemon: "寶可夢冠軍", silver: "白銀之城" }
  };
  function gameLabelByKoName(label) {
    if (lang !== "en" && lang !== "zh") return label;
    if (GAME_NAMES[lang][label]) return GAME_NAMES[lang][label]; /* label 없이 g 슬러그만 온 경우 */
    var keys = Object.keys(GAME_NAMES.ko);
    for (var i = 0; i < keys.length; i++) {
      if (GAME_NAMES.ko[keys[i]] === label) return GAME_NAMES[lang][keys[i]];
    }
    return label;
  }

  function readList(key) {
    try {
      var v = JSON.parse(window.localStorage.getItem(key) || "null");
      return Array.isArray(v) ? v : [];
    } catch (e) { return []; }
  }
  function pathOf(url) {
    var s = String(url || "").trim();
    if (!s) return "";
    s = s.replace(/^https?:\/\/[^/]+/i, "");
    if (s.charAt(0) !== "/") return "";
    return s;
  }
  function basePath(url) { return pathOf(url).split("#")[0].split("?")[0]; }

  /* 순수 함수: 이어하기 1개 고르기 (테스트에서 그대로 호출) */
  function pickContinue(resume, visited, favUrls, currentPath) {
    var favSet = {};
    (favUrls || []).forEach(function (u) { var p = basePath(u); if (p) favSet[p] = true; });
    var toolRoot = /^\/(?:ko\/|en\/|zh-hant\/)?(?:codes|calendar|feed|my)\/?$/;
    var homeRoot = /^\/(?:ko|en|zh-hant)?\/?(?:index\.html)?$/;
    var cands = [];
    function push(label, url, t, order) {
      var href = pathOf(url);
      var base = basePath(url);
      var name = String(label || "").replace(/\s+/g, " ").replace(/^[★☆×\s]+/, "").trim();
      if (!href || !base || !name) return;
      if (favSet[base] || toolRoot.test(base) || homeRoot.test(base)) return;
      if (currentPath && base === currentPath) return;
      cands.push({ label: name.slice(0, 26), url: href, t: typeof t === "number" ? t : 0, order: order });
    }
    (Array.isArray(resume) ? resume : []).forEach(function (r, i) {
      if (r) push(r.label, r.url, r.t, i);
    });
    (Array.isArray(visited) ? visited : []).forEach(function (v, i) {
      if (v) push(v.title, v.url, v.t, 100 + i);
    });
    if (!cands.length) return null;
    cands.sort(function (a, b) { return (b.t - a.t) || (a.order - b.order); });
    return { label: cands[0].label, url: cands[0].url };
  }

  /* 순수 함수: 임박(D-7 이내) 미복사 쿠폰 — 즐겨찾기 게임 먼저, 그 안에서는 만료 임박순 유지 */
  function urgentCoupons(eligible, favSlugs, limit) {
    var favGames = {};
    (favSlugs || []).forEach(function (slug) {
      var g = SLUG_TO_CODE[slug];
      if (g) favGames[g] = true;
    });
    var urgent = (eligible || []).filter(function (it) {
      return it && it.code && it.info && !it.info.expired &&
        it.info.dday !== null && it.info.dday !== undefined && it.info.dday <= 7;
    });
    var favFirst = urgent.filter(function (it) { return favGames[it.code.g]; });
    var rest = urgent.filter(function (it) { return !favGames[it.code.g]; });
    return favFirst.concat(rest).slice(0, limit || 2);
  }

  /* 순수 함수(204-B): 가장 가까운 마감 — 기한이 확인된 활성 쿠폰만.
     만료일 미정(dday null)·이미 지난 쿠폰은 제외해 없는 날짜를 만들지 않는다.
     game 을 주면 그 게임만. 반환 {dday, count(같은 날 마감 수)} 또는 null. */
  function nearestDeadline(eligible, game) {
    var best = null, count = 0;
    (eligible || []).forEach(function (it) {
      if (!it || !it.code || !it.info || it.info.expired) return;
      if (game && it.code.g !== game) return;
      var d = it.info.dday;
      if (typeof d !== "number" || !isFinite(d) || d < 0) return;
      if (best === null || d < best) { best = d; count = 1; }
      else if (d === best) count += 1;
    });
    return best === null ? null : { dday: best, count: count };
  }

  /* 순수 함수(204-B): D-day 표기 — 오늘/내일은 말로, 그 뒤는 D-n. */
  function deadlineLabel(dday) {
    if (typeof dday !== "number" || !isFinite(dday) || dday < 0) return "";
    if (dday === 0) return L.today;
    if (dday === 1) return L.tomorrow;
    return L.ddayPre + dday + L.ddaySuf;
  }

  /* 순수 함수(204-B): 다음 KST 자정까지 ms — dday 가 KST 날짜 기준이라
     자정 롤오버도 KST 로 맞춘다(nexa-shared-data todayNum 과 같은 기준). */
  function msUntilNextKstMidnight(now) {
    var t = (now instanceof Date ? now : new Date()).getTime();
    var kst = new Date(t + 9 * 3600000);
    var nextUtcMidnight = Date.UTC(kst.getUTCFullYear(), kst.getUTCMonth(), kst.getUTCDate() + 1);
    return nextUtcMidnight - 9 * 3600000 - t;
  }

  function couponCountsByGame(eligible) {
    var counts = {};
    (eligible || []).forEach(function (it) {
      if (it && it.code && it.code.g) counts[it.code.g] = (counts[it.code.g] || 0) + 1;
    });
    return counts;
  }

  function eligibleNow() {
    var api = window.NEXA_CODES;
    if (!api || typeof api.getEligibleCodes !== "function") return null;
    try {
      var used = typeof api.loadUsed === "function" ? api.loadUsed() : {};
      var reported = typeof api.loadReportedExpired === "function" ? api.loadReportedExpired() : {};
      return api.getEligibleCodes(used, new Date(), reported);
    } catch (e) { return null; }
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
      .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function toast(msg) {
    var t = document.querySelector(".nx138-toast");
    if (!t) {
      t = document.createElement("div"); t.className = "nx138-toast";
      t.setAttribute("role", "status"); t.setAttribute("aria-live", "polite");
      document.body.appendChild(t);
    }
    t.textContent = ""; t.classList.add("on");
    clearTimeout(t._h203);
    setTimeout(function () { t.textContent = msg; }, 30);
    t._h203 = setTimeout(function () { t.classList.remove("on"); }, 2200);
  }
  function copyCoupon(id, code) {
    function done() {
      var api = window.NEXA_CODES;
      if (api && typeof api.saveUsed === "function") {
        var used = typeof api.loadUsed === "function" ? api.loadUsed() : {};
        used[id] = true;
        api.saveUsed(used);
      }
      toast(L.copied);
      if (window.__NEXAHUB__ && window.__NEXAHUB__.syncCodesBadge) window.__NEXAHUB__.syncCodesBadge();
      render();
    }
    function fail() { toast(L.fail); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).then(done, fail);
    } else {
      var ta = document.createElement("textarea"); ta.value = code;
      ta.style.position = "fixed"; ta.style.opacity = "0";
      document.body.appendChild(ta); ta.select();
      try { document.execCommand("copy") ? done() : fail(); } catch (e) { fail(); }
      ta.remove();
    }
  }

  function injectStyle() {
    if (document.querySelector("style[data-nx203]")) return;
    var st = document.createElement("style");
    st.setAttribute("data-nx203", "");
    st.textContent =
      ".nx203-cont{max-width:min(62vw,340px);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}" +
      ".nx203-cont b{color:var(--nx-accent,#c9184a);font-weight:900}" +
      ".nx203-badge em{font-style:normal;font-weight:900;color:var(--nx-down,#c9184a)}" +
      ".nx203-pin-badge{flex:none;margin-left:2px;padding:1px 7px;border-radius:999px;" +
      "background:var(--nx-accent,#c9184a);color:#fff;font-size:11px;font-weight:900;line-height:1.5;white-space:nowrap}";
    document.head.appendChild(st);
  }

  function codesHref() {
    var badge = document.querySelector("[data-home-codes-badge]");
    var link = badge && badge.closest ? badge.closest("a[href]") : null;
    return (link && link.getAttribute("href")) || "/codes/";
  }

  function renderPinnedBadges(counts, eligible) {
    Array.prototype.forEach.call(document.querySelectorAll("[data-pinned-list] .nh-pinned-item"), function (li) {
      var old = li.querySelector(".nx203-pin-badge");
      if (old) old.remove();
      var remove = li.querySelector("[data-fav-remove]");
      var slug = remove && remove.getAttribute("data-fav-remove");
      var game = slug && SLUG_TO_CODE[slug];
      var n = game ? (counts[game] || 0) : 0;
      if (!n) return;
      var link = li.querySelector(".nh-pinned-link");
      if (!link) return;
      var badge = document.createElement("span");
      badge.className = "nx203-pin-badge";
      var near = nearestDeadline(eligible, game);
      badge.textContent = L.pinBadge + " " + n + (near ? " · " + deadlineLabel(near.dday) : "");
      if (near) badge.setAttribute("data-nx204-dday", String(near.dday));
      badge.setAttribute("aria-label", L.uncopied + " " + n + L.unit +
        (near ? ", " + deadlineLabel(near.dday) + " " + near.count + L.unit : ""));
      link.appendChild(badge);
    });
  }

  function render() {
    var home = document.querySelector(".nh-home");
    if (!home) return;
    injectStyle();
    var favs = readList(FAV_KEY).filter(function (f) { return f && f.slug; });
    var eligible = eligibleNow();
    var counts = couponCountsByGame(eligible || []);
    renderPinnedBadges(counts, eligible || []);

    var cont = pickContinue(readList(RESUME_KEY), readList(VISIT_KEY),
      favs.map(function (f) { return f.url; }),
      (typeof location !== "undefined" && location.pathname) || "");
    var urgent = urgentCoupons(eligible || [], favs.map(function (f) { return f.slug; }), 2);
    var uncopied = eligible ? eligible.length : 0;

    var strip = home.querySelector(".nx138-routine");
    if (!cont && !uncopied) {
      if (strip) strip.remove();
      home.classList.add("nx138-nostrip");
      return;
    }
    if (!strip) {
      strip = document.createElement("div");
      strip.className = "nx138-routine";
      strip.setAttribute("data-component", "GamerRoutineStrip");
      var jump = home.querySelector(".nh-jump");
      if (jump && jump.nextSibling) home.insertBefore(strip, jump.nextSibling);
      else home.insertBefore(strip, home.firstChild);
    }
    home.classList.remove("nx138-nostrip");
    strip.setAttribute("data-nx203", "");

    var html = "";
    if (cont) {
      html += '<a class="nx138-chip nx203-cont" href="' + esc(cont.url) + '" data-nx203-continue>' +
        "<b>" + esc(L.cont) + "</b> " + esc(cont.label) + ' <span aria-hidden="true">→</span></a>';
    }
    if (uncopied > 0) {
      var nearAll = nearestDeadline(eligible || []);
      var nearTxt = nearAll
        ? ' · <em data-nx204-deadline="' + nearAll.dday + '">' + esc(deadlineLabel(nearAll.dday)) +
          (nearAll.count > 1 ? " " + nearAll.count + esc(L.unit) : "") + "</em>"
        : "";
      html += '<a class="nx138-chip nx203-badge" href="' + esc(codesHref()) + '" data-nx203-uncopied="' + uncopied + '">' +
        esc(L.uncopied) + " <em>" + uncopied + esc(L.unit) + "</em>" + nearTxt +
        ' <span aria-hidden="true">→</span></a>';
    }
    urgent.forEach(function (it) {
      var c = it.code;
      var when = deadlineLabel(it.info.dday);
      var glabel = gameLabelByKoName(c.label || c.g);
      html += '<button type="button" class="nx138-chip nx138-coupon" data-nx203-copy="' +
        esc(c.g + ":" + c.code) + '" data-code="' + esc(c.code) + '" aria-label="' +
        esc(glabel + " " + c.code + " " + L.copy) + '">' +
        esc(glabel) + " <code>" + esc(c.code) + "</code> <em>" + esc(when) + "</em></button>";
    });
    strip.innerHTML = html;
    Array.prototype.forEach.call(strip.querySelectorAll("[data-nx203-copy]"), function (btn) {
      btn.addEventListener("click", function () {
        copyCoupon(btn.getAttribute("data-nx203-copy"), btn.getAttribute("data-code"));
      });
    });
  }

  function ready(fn) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", fn);
    else fn();
  }
  ready(render);
  /* 204-B: 열어 둔 탭도 KST 자정에 D-day 를 다시 계산한다(날짜가 바뀌면 하루 감소). */
  (function scheduleMidnight() {
    try {
      setTimeout(function () { render(); scheduleMidnight(); },
        Math.min(msUntilNextKstMidnight(new Date()) + 1000, 2147483647));
    } catch (e) {}
  })();
  try {
    window.addEventListener("storage", function (event) {
      var keys = [RESUME_KEY, VISIT_KEY, FAV_KEY, USED_KEY, REPORTED_KEY];
      if (event && event.key && keys.indexOf(event.key) === -1) return;
      render();
    });
    window.addEventListener("nexa:favs", render);
    window.addEventListener("pageshow", render);
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) render();
    });
  } catch (e) {}

  window.__NEXA203B__ = { pickContinue: pickContinue, urgentCoupons: urgentCoupons,
                          couponCountsByGame: couponCountsByGame, render: render,
                          nearestDeadline: nearestDeadline, deadlineLabel: deadlineLabel,
                          msUntilNextKstMidnight: msUntilNextKstMidnight };
})();
