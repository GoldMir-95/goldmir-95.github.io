/* NEXA — 069-E 홈 한 화면 흐름 (의존성 없음 · 허브 전용)
 *
 *   ① 내 게임 우선 랭킹 — 즐겨찾기(nexa:favs:v1) → 최근 방문(nexa:visited:v1) → 인기 게임 순.
 *      즐겨찾기가 없으면 인기 게임이 그대로 랭킹을 채웁니다.
 *   ② 빠른 이동 — 핵심 허브 타일(쿠폰·일정·피드·MY) 아래 오늘 마감 쿠폰·오늘 일정·진행 중 이벤트·
 *      오늘 소식·남은 숙제 칩. 값은 data-today-data(오늘의 NEXA)와 localStorage 에서만 셉니다.
 *   ③ 게임 목록(#games) — 내 게임(즐겨찾기·최근 방문) 카드를 장르 묶음 맨 앞으로 끌어올리고
 *      '내 게임'·'최근 방문' 배지를 붙입니다.
 *   ④ nexa:favs:v1 · nexa:visited:v1 · nexa:recent-search:v1 · nexa:codes:used 변경
 *      (storage · NexaSync nexasync:change · pageshow · visibilitychange · focus)을 즉시 반영합니다.
 *
 * · 저장소는 읽기만 합니다. · 순수 함수(buildRanking · buildChips)는 window.NEXA_HOME 으로 노출해 테스트합니다.
 */
(function (global) {
  "use strict";
  if (!global || global.NEXA_HOME) return;

  var FAV_KEY = "nexa:favs:v1";
  var VISIT_KEY = "nexa:visited:v1";
  var USED_KEY = "nexa:codes:used";
  var SEARCH_KEY = "nexa:recent-search:v1";
  var TASKS_KEY = "nexa:my:tasks:v1";
  var SORT_KEY = "nexa:hub-sort:v1"; /* 070-A/#119 genre.js 정렬 저장값 */
  var TOOL_SLUGS = { codes: true, calendar: true, feed: true, my: true };
  var MAX_RANK = 5;
  var KST_OFFSET_MS = 9 * 3600000;
  var DAY_MS = 86400000;
  var MAX_TIMER_DELAY = 2147483647; /* setTimeout 상한(브라우저 32비트) */

  function esc(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }

  function readRaw(key) {
    try { return global.localStorage ? global.localStorage.getItem(key) : null; }
    catch (error) { return null; }
  }
  function readList(key) {
    var raw = readRaw(key);
    if (!raw) return [];
    try { var value = JSON.parse(raw); return Array.isArray(value) ? value : []; }
    catch (error) { return []; }
  }
  function readMap(key) {
    var raw = readRaw(key);
    if (!raw) return {};
    try {
      var value = JSON.parse(raw);
      return value && typeof value === "object" && !Array.isArray(value) ? value : {};
    } catch (error) { return {}; }
  }
  function slugOf(item) {
    if (typeof item === "string") return item;
    return item && typeof item.slug === "string" ? item.slug : "";
  }

  /* ---------- 저장소: 즐겨찾기(게임만) · 최근 방문(최신순) ---------- */
  function favSlugs() {
    var out = [], seen = {};
    readList(FAV_KEY).forEach(function (item) {
      var slug = String(slugOf(item) || "").trim();
      if (!slug || seen[slug] || TOOL_SLUGS[slug]) return;
      seen[slug] = true;
      out.push(slug);
    });
    return out;
  }
  function visitedList() {
    var out = [];
    readList(VISIT_KEY).forEach(function (item, i) {
      if (!item || !item.slug) return;
      var t = Number(item.t);
      out.push({ slug: String(item.slug), title: String(item.title || ""), url: String(item.url || ""),
                 t: isFinite(t) && t > 0 ? t : (1000000 - i) });
    });
    return out;
  }

  /* ---------- 순수 함수 ① 내 게임 우선 랭킹 ----------
     catalog: 인기 순 게임 메타 [{slug,name,url,color,img,feat}] · favs/visited: 저장 배열(또는 slug 문자열) */
  function buildRanking(catalog, favs, visited, max) {
    var limit = max || MAX_RANK;
    var bySlug = {}, order = [], seen = {};
    (catalog || []).forEach(function (c) {
      if (!c || !c.slug || bySlug[c.slug] || TOOL_SLUGS[c.slug]) return;
      bySlug[c.slug] = c;
      order.push(c);
    });
    var out = [];
    function push(slug, kind) {
      if (!slug || !bySlug[slug] || seen[slug]) return;
      seen[slug] = true;
      var c = bySlug[slug];
      out.push({ slug: slug, name: c.name || slug, url: c.url || "#", color: c.color || "",
                 img: c.img || "", feat: c.feat || "", kind: kind, rank: 0 });
    }
    (favs || []).forEach(function (item) { push(String(slugOf(item) || ""), "fav"); });
    var vis = (visited || []).map(function (item, i) {
      var t = Number(item && item.t);
      return { slug: String(slugOf(item) || ""), t: isFinite(t) && t > 0 ? t : (1000000 - i) };
    }).sort(function (a, b) { return b.t - a.t; });
    vis.forEach(function (item) { push(item.slug, "visited"); });
    order.forEach(function (c) { push(c.slug, "popular"); });
    return out.slice(0, limit).map(function (row, i) { row.rank = i + 1; return row; });
  }

  /* ---------- 순수 함수 ② 오늘 빠른 칩 ----------
     payload: data-today-data JSON · opts: {favSlugs, used, tasks:{count}, now, href, labels} */
  function kstParts(ms) {
    var d = new Date(ms + KST_OFFSET_MS);
    return { y: d.getUTCFullYear(), m: pad(d.getUTCMonth() + 1), d: pad(d.getUTCDate()) };
  }
  function kstDateKey(ms) {
    var p = kstParts(ms);
    return p.y + "-" + p.m + "-" + p.d;
  }
  function parseEnd(ends) {
    var s = String(ends || "").trim();
    if (!s) return null;
    if (/T\d{2}:\d{2}/.test(s)) {
      var hasSec = /T\d{2}:\d{2}:\d{2}/.test(s);
      var hasZone = /(Z|[+-]\d{2}:?\d{2})$/.test(s);
      var d = new Date(s + (hasSec ? "" : ":00") + (hasZone ? "" : "+09:00"));
      return isNaN(d.getTime()) ? null : { exact: d.getTime(), date: "" };
    }
    if (/^\d{4}-\d{2}-\d{2}$/.test(s.slice(0, 10))) return { exact: null, date: s.slice(0, 10) };
    return null;
  }
  function fill(tpl, n) { return String(tpl === null || tpl === undefined ? "" : tpl).replace("{n}", String(n)); }

  /* ---------- 순수 함수 ③ 다음 시간 경계 ----------
     홈을 열어 둔 채 시각이 지나도 타일·빠른 칩이 따라오도록 가장 가까운 경계를 계산합니다.
     · 정확 만료 시각(end)          — 그 순간부터 만료
     · 24시간 진입 경계(end - 24h)   — 남은 시간이 24시간 이하가 되어 칩 집계에 들어오는 시각
     · KST 자정                      — 날짜만 있는 쿠폰 만료 · 오늘 날짜 변경
     · 숙제 일일 초기화 시각(opts.resetHours) — 남은 숙제 숫자가 바뀌는 시각 */
  function kstDayStartMs(ms) {
    return Math.floor((ms + KST_OFFSET_MS) / DAY_MS) * DAY_MS - KST_OFFSET_MS;
  }
  function nextKstMidnight(ms) {
    return kstDayStartMs(ms) + DAY_MS;
  }
  function nextKstHour(ms, hour) {
    var h = Number(hour);
    if (!isFinite(h) || h < 0 || h >= 24) return null;
    var d = new Date(ms + KST_OFFSET_MS);
    var candidate = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), Math.floor(h), 0, 0, 0) - KST_OFFSET_MS;
    while (candidate <= ms) candidate += DAY_MS;
    return candidate;
  }
  function nextRefreshTime(payload, opts) {
    var o = opts || {};
    var nowMs = o.now !== undefined ? new Date(o.now).getTime() : Date.now();
    if (!isFinite(nowMs)) return null;
    var data = payload || {};
    var used = o.used || {};
    var next = null;
    function consider(ms) {
      if (ms === null || ms === undefined || !isFinite(ms)) return;
      if (ms > nowMs && (next === null || ms < next)) next = ms;
    }
    if (Array.isArray(data.codes)) {
      data.codes.forEach(function (row) {
        if (!Array.isArray(row)) return;
        var g = String(row[0] || ""), code = String(row[2] || "");
        var status = String(row[4] || "");
        if (status !== "official" || !code) return;
        if (used[g + ":" + code]) return;
        var end = parseEnd(row[3]);
        if (!end) return;
        if (end.exact !== null) {
          consider(end.exact);
          consider(end.exact - DAY_MS);
        } else if (end.date) {
          /* 날짜만 있는 쿠폰은 그날이 끝나는 다음 KST 00:00 에 만료됩니다. */
          var parts = end.date.split("-");
          var endOfDay = Date.UTC(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2])) + DAY_MS - KST_OFFSET_MS;
          consider(endOfDay);
        }
      });
    }
    consider(nextKstMidnight(nowMs));
    (o.resetHours || []).forEach(function (hour) { consider(nextKstHour(nowMs, hour)); });
    return next;
  }

  function buildChips(payload, opts) {
    var o = opts || {};
    var nowMs = o.now !== undefined ? new Date(o.now).getTime() : Date.now();
    var todayKey = kstDateKey(nowMs);
    var favs = o.favSlugs || [];
    var favSet = null;
    if (favs.length) { favSet = {}; favs.forEach(function (s) { favSet[s] = true; }); }
    function inScope(slug) { return !favSet || !!favSet[slug]; }
    var used = o.used || {};
    var data = payload || {};
    var labels = o.labels || {};
    var href = o.href || {};
    var chips = [];

    function countCoupons(scoped) {
      var n = 0;
      if (!Array.isArray(data.codes)) return n;
      data.codes.forEach(function (row) {
        if (!Array.isArray(row)) return;
        var g = String(row[0] || ""), slug = String(row[1] || g), code = String(row[2] || "");
        var status = String(row[4] || "");
        if (status !== "official" || !code) return;
        if (scoped && !inScope(slug)) return;
        if (used[g + ":" + code]) return;
        var end = parseEnd(row[3]);
        if (!end) return;
        if (end.exact !== null) {
          var left = end.exact - nowMs;
          if (left <= 0) return;
          if (kstDateKey(end.exact) === todayKey || left <= DAY_MS) n += 1;
        } else if (end.date && end.date >= todayKey && end.date === todayKey) {
          n += 1;
        }
      });
      return n;
    }

    /* 오늘 일정·진행 중 이벤트·오늘 소식 — 즐겨찾기(내 게임) 기준을 먼저 세고,
       내 게임에 없으면 전체 기준으로 채워 빠른 이동 칩이 비지 않게 합니다. */
    function countEvents(scoped) {
      var events = 0, ongoing = 0;
      if (!Array.isArray(data.events)) return { events: 0, ongoing: 0 };
      data.events.forEach(function (row) {
        if (!Array.isArray(row)) return;
        var slug = String(row[0] || ""), start = String(row[1] || "").slice(0, 10);
        var end = String(row[2] || row[1] || "").slice(0, 10), kind = String(row[3] || "");
        if (scoped && !inScope(slug)) return;
        if (start && end && start <= todayKey && todayKey <= end) {
          events += 1;
          if (kind === "event" || kind === "banner") ongoing += 1;
        }
      });
      return { events: events, ongoing: ongoing };
    }
    function countNews(scoped) {
      var n = 0;
      if (!Array.isArray(data.news)) return n;
      data.news.forEach(function (row) {
        if (!Array.isArray(row)) return;
        if (scoped && !inScope(String(row[0] || ""))) return;
        if (String(row[1] || "").slice(0, 10) === todayKey) n += 1;
      });
      return n;
    }

    var couponFav = favSet ? countCoupons(true) : 0;
    var couponAll = couponFav > 0 ? couponFav : countCoupons(false);
    if (couponAll > 0 && labels.coupon) {
      chips.push({ key: "coupon", label: fill(labels.coupon, couponAll),
        href: String(href.codes || "/codes/") + (couponFav > 0 ? "#today-favs" : "#today-all") });
    }
    var evFav = favSet ? countEvents(true) : { events: 0, ongoing: 0 };
    var evAll = evFav.events > 0 ? evFav : countEvents(false);
    if (evAll.events > 0 && labels.events) {
      chips.push({ key: "events", label: fill(labels.events, evAll.events), href: String(href.calendar || "/calendar/") });
    } else if (evAll.ongoing > 0 && labels.ongoing) {
      chips.push({ key: "ongoing", label: fill(labels.ongoing, evAll.ongoing), href: String(href.calendar || "/calendar/") });
    }
    var newsFav = favSet ? countNews(true) : 0;
    var newsAll = newsFav > 0 ? newsFav : countNews(false);
    if (newsAll > 0 && labels.news) {
      chips.push({ key: "news", label: fill(labels.news, newsAll), href: String(href.feed || "/feed/") });
    }
    var tasks = o.tasks || {};
    if (tasks.count > 0 && labels.tasks) {
      chips.push({ key: "tasks", label: fill(labels.tasks, tasks.count),
        href: String(href.my || "/my/") + "#tab-tasks" });
    }
    return chips;
  }

  global.NEXA_HOME = {
    buildRanking: buildRanking,
    buildChips: buildChips,
    parseEnd: parseEnd,
    nextRefreshTime: nextRefreshTime,
    favSlugs: favSlugs,
    visitedList: visitedList,
    refresh: null
  };

  /* ---------- DOM (허브에서만 동작) ---------- */
  if (typeof document === "undefined" || !document.querySelector) return;
  var rootEl = document.querySelector("[data-hf]");
  if (!rootEl) return;

  var labels = {
    badgeMine: rootEl.getAttribute("data-label-badge-mine") || "",
    badgeVisited: rootEl.getAttribute("data-label-badge-visited") || "",
    badgePopular: rootEl.getAttribute("data-label-badge-popular") || "",
    subMine: rootEl.getAttribute("data-label-sub-mine") || "",
    subPopular: rootEl.getAttribute("data-label-sub-popular") || "",
    cardMine: rootEl.getAttribute("data-label-card-mine") || "",
    cardVisited: rootEl.getAttribute("data-label-card-visited") || "",
    coupon: rootEl.getAttribute("data-label-coupon") || "",
    events: rootEl.getAttribute("data-label-events") || "",
    ongoing: rootEl.getAttribute("data-label-ongoing") || "",
    news: rootEl.getAttribute("data-label-news") || "",
    tasks: rootEl.getAttribute("data-label-tasks") || ""
  };
  var hrefs = {
    codes: rootEl.getAttribute("data-href-codes") || "/codes/",
    calendar: rootEl.getAttribute("data-href-calendar") || "/calendar/",
    feed: rootEl.getAttribute("data-href-feed") || "/feed/",
    my: rootEl.getAttribute("data-href-my") || "/my/"
  };

  function catalogFromDom() {
    var out = [], seen = {};
    function push(slug, source) {
      if (!slug || seen[slug] || TOOL_SLUGS[slug] || !source || !source.querySelector) return;
      var btn = source.querySelector("[data-fav-toggle]");
      if (!btn) return;
      var name = String(btn.getAttribute("data-fav-name") || "").trim();
      var url = String(btn.getAttribute("data-fav-url") || "").trim();
      if (!name || !url) return;
      var feat = String(btn.getAttribute("data-fav-feat") || "").trim();
      if (!feat) {
        var featEl = source.querySelector(".game-card-summary");
        if (featEl) feat = String(featEl.textContent || "").replace(/\s+/g, " ").trim();
      }
      seen[slug] = true;
      out.push({
        slug: slug, name: name, url: url,
        color: String(btn.getAttribute("data-fav-color") || "").trim(),
        img: String(btn.getAttribute("data-fav-img") || "").trim(),
        feat: feat
      });
    }
    Array.prototype.forEach.call(document.querySelectorAll(".pop-card[data-pop-slug]"), function (card) {
      push(card.getAttribute("data-pop-slug"), card);
    });
    Array.prototype.forEach.call(document.querySelectorAll("#games [data-genre-card]"), function (card) {
      if (card.getAttribute("data-genre") === "tools") return;
      push(card.getAttribute("data-slug"), card);
    });
    return out;
  }

  function thumbHtml(item) {
    var name = item.name || item.slug || "?";
    var mark = String(name).trim().charAt(0).toUpperCase() || "?";
    var inner = '<span class="cover-fallback" aria-hidden="true"><span class="cover-fallback-mark">' + esc(mark) + "</span></span>";
    if (item.img) {
      inner += '<img src="' + esc(item.img) + '" alt="" width="720" height="405" loading="lazy" decoding="async" ' +
        'onerror="this.style.display=&quot;none&quot;;window.NXS&amp;&amp;NXS.coverFail(this)">';
    }
    return '<span class="hf-rank-thumb" data-cover-slot="' + esc(item.slug) + '" data-cover-name="' + esc(name) +
      '" style="--hf-accent:' + esc(item.color || "#8b93a7") + '">' + inner + "</span>";
  }

  function rankRowHtml(item) {
    var badge = item.kind === "fav" ? labels.badgeMine
      : (item.kind === "visited" ? labels.badgeVisited : labels.badgePopular);
    return '<li class="hf-rank-item">' +
      '<a class="hf-rank-row" href="' + esc(item.url || "#") + '" data-hf-slug="' + esc(item.slug) +
      '" data-hf-kind="' + esc(item.kind) + '">' +
      '<span class="hf-rank-num" aria-hidden="true">' + item.rank + "</span>" +
      thumbHtml(item) +
      '<span class="hf-rank-main"><span class="hf-rank-name">' + esc(item.name || item.slug) + "</span>" +
      (item.feat ? '<span class="hf-rank-sub">' + esc(item.feat) + "</span>" : "") + "</span>" +
      '<span class="hf-rank-badge" data-hf-badge="' + esc(item.kind) + '">' + esc(badge) + "</span>" +
      '<span class="hf-rank-arrow" aria-hidden="true">›</span></a></li>';
  }

  function renderRanking() {
    var list = rootEl.querySelector("[data-hf-rank-list]");
    if (!list) return;
    var ranking = buildRanking(catalogFromDom(), favSlugs(), visitedList(), MAX_RANK);
    var hasMine = false;
    ranking.forEach(function (row) { if (row.kind !== "popular") hasMine = true; });
    var sub = rootEl.querySelector("[data-hf-rank-sub]");
    if (sub) sub.textContent = hasMine ? labels.subMine : labels.subPopular;
    list.innerHTML = ranking.map(rankRowHtml).join("");
  }

  /* 072-E/#119: 지금 #games 정렬 모드 — genre.js 가 저장한 값(기본 default · 최신 fresh · 이름 name).
     저장값이 없으면 눌린 정렬 버튼으로 판단하고, 그 밖에는 기본 정렬입니다. */
  function hubSortMode() {
    var raw = String(readRaw(SORT_KEY) || "").trim();
    if (raw === "fresh" || raw === "name" || raw === "default") return raw;
    var btn = document.querySelector ? document.querySelector('[data-game-sort][aria-pressed="true"]') : null;
    var pressed = btn && btn.getAttribute ? String(btn.getAttribute("data-game-sort") || "").trim() : "";
    return (pressed === "fresh" || pressed === "name") ? pressed : "default";
  }

  /* 전체 게임 목록(#games): 내 게임을 장르 묶음 맨 앞으로 + 배지
     072-E/#119 리뷰: 개인화 순서는 기본 정렬에서만 적용합니다. 이름순·최신순에서는
     genre.js 가 고른 순서를 그대로 두고(배지·is-mine 만 갱신) 선택한 정렬을 덮어쓰지 않습니다. */
  function syncGamesFirst() {
    var favs = favSlugs();
    var vis = visitedList();
    var favIdx = {}, visIdx = {};
    favs.forEach(function (slug, i) { favIdx[slug] = i; });
    vis.forEach(function (item, i) { if (!(item.slug in favIdx) && !(item.slug in visIdx)) visIdx[item.slug] = i; });
    var personalize = hubSortMode() === "default";

    if (personalize) {
      Array.prototype.forEach.call(document.querySelectorAll("#games .game-grid"), function (grid) {
        var cards = Array.prototype.slice.call(grid.children);
        cards.forEach(function (card, i) {
          if (!card.hasAttribute || card.hasAttribute("data-hf-orig")) return;
          /* genre.js 가 붙인 data-sort-idx 가 원래(기본) 순서입니다. 이름순·최신순으로 열린 화면에서도
             기본 순서를 정확히 복원하기 위해 있으면 그 값을 씁니다. */
          var sortIdx = card.getAttribute ? card.getAttribute("data-sort-idx") : null;
          card.setAttribute("data-hf-orig", sortIdx !== null && sortIdx !== undefined && sortIdx !== "" ? sortIdx : String(i));
        });
        function rankOf(card) {
          var slug = card.getAttribute ? (card.getAttribute("data-slug") || "") : "";
          if (slug in favIdx) return favIdx[slug];
          if (slug in visIdx) return 100 + visIdx[slug];
          return 1000 + Number(card.getAttribute("data-hf-orig") || 0);
        }
        cards.sort(function (a, b) { return rankOf(a) - rankOf(b); });
        cards.forEach(function (card) { grid.appendChild(card); });
      });
    }

    Array.prototype.forEach.call(document.querySelectorAll("#games .game-card[data-slug]"), function (card) {
      var slug = card.getAttribute("data-slug") || "";
      var isFav = slug in favIdx;
      var isVis = !isFav && slug in visIdx;
      if (card.classList) card.classList.toggle("is-mine", isFav);
      var tags = card.querySelector ? card.querySelector(".game-card-cover-tags") : null;
      if (!tags) return;
      var badge = tags.querySelector ? tags.querySelector(".hf-card-badge") : null;
      if (!isFav && !isVis) {
        if (badge && badge.parentNode) badge.parentNode.removeChild(badge);
        return;
      }
      if (!badge) {
        badge = document.createElement("span");
        tags.appendChild(badge);
      }
      badge.className = "nx-tag hf-card-badge" + (isFav ? "" : " is-visited");
      badge.setAttribute("data-hf-card-badge", isFav ? "fav" : "visited");
      badge.textContent = isFav ? labels.cardMine : labels.cardVisited;
      if (isFav && tags.insertBefore) tags.insertBefore(badge, tags.firstChild);
    });
  }

  function tasksInfo() {
    var el = document.querySelector('[data-today-value="tasks"]');
    if (!el) return { count: 0 };
    var tile = el.closest ? el.closest("[data-today-tile]") : null;
    var state = tile && tile.getAttribute ? (tile.getAttribute("data-today-state") || "") : "";
    var text = String(el.textContent || "").trim();
    if (state === "setup" || state === "missing") return { count: 0 };
    return { count: /^\d+$/.test(text) ? parseInt(text, 10) : 0 };
  }

  function currentPayload() {
    var dataEl = document.querySelector("[data-today-data]");
    if (!dataEl) return null;
    try { return JSON.parse(dataEl.textContent || dataEl.innerHTML || "null"); }
    catch (error) { return null; }
  }

  function renderQuickChips(nowDate) {
    var box = rootEl.querySelector("[data-hf-chips]");
    if (!box) return;
    var payload = currentPayload();
    if (!payload) { box.hidden = true; return; }
    var now = nowDate instanceof Date ? nowDate : new Date();
    var chips = buildChips(payload, {
      favSlugs: favSlugs(), used: readMap(USED_KEY), tasks: tasksInfo(), now: now,
      href: hrefs,
      labels: { coupon: labels.coupon, events: labels.events, ongoing: labels.ongoing,
                news: labels.news, tasks: labels.tasks }
    });
    box.innerHTML = chips.map(function (c) {
      return '<a class="hf-chip" href="' + esc(c.href) + '" data-hf-chip="' + esc(c.key) + '">' + esc(c.label) + "</a>";
    }).join("");
    box.hidden = chips.length === 0;
  }

  /* 오늘 타일(today.js)을 먼저 다시 계산합니다 — tasksInfo()가 타일의 숫자를 읽으므로
     칩(renderQuickChips)보다 반드시 앞서야 합니다. */
  function refreshTodayTiles(nowDate) {
    var api = global.__NEXATODAY__;
    if (api && typeof api.apply === "function") {
      try { api.apply(nowDate instanceof Date ? nowDate : new Date()); return true; }
      catch (error) {}
    }
    try {
      if (document.dispatchEvent) {
        var event;
        try { event = new CustomEvent("nexa:today"); }
        catch (error) { event = document.createEvent("Event"); event.initEvent("nexa:today", false, false); }
        document.dispatchEvent(event);
      }
    } catch (error) {}
    return false;
  }

  /* 숙제 일일 초기화 시각 — today.js 와 같은 게임별 초기화 시각을 씁니다. */
  function taskResetHours(payload) {
    var out = [], seen = {};
    var tasks = payload && payload.tasks;
    if (!tasks || typeof tasks !== "object") return out;
    var store = readMap(TASKS_KEY);
    var api = global.__NEXATODAY__;
    Object.keys(tasks).forEach(function (slug) {
      var hour = 5;
      if (api && typeof api.resetHourForGame === "function") {
        try { hour = Number(api.resetHourForGame(slug, store)); } catch (error) { hour = 5; }
      } else if (slug === "lol" || slug === "tft") {
        hour = 0;
      }
      if (isFinite(hour) && hour >= 0 && hour < 24 && !seen[hour]) { seen[hour] = true; out.push(hour); }
    });
    return out;
  }

  /* ---------- 시간 경계 타이머 ----------
     홈을 열어 둔 채 다음 마감·24시간 진입·KST 자정(·숙제 초기화)을 지나면
     단일 setTimeout 로 오늘 타일 → 빠른 칩 순서로 다시 계산합니다.
     32비트 상한(2147483647ms)을 넘는 간격은 상한만큼 끊어 재예약합니다. */
  var refreshTimer = null;
  var refreshTarget = null;

  function armRefreshTimer(target, nowMs) {
    if (refreshTimer !== null && typeof global.clearTimeout === "function") global.clearTimeout(refreshTimer);
    refreshTimer = null;
    refreshTarget = null;
    if (target === null || target === undefined || !isFinite(target) || typeof global.setTimeout !== "function") return null;
    var remaining = target - nowMs;
    if (!isFinite(remaining) || remaining < 0) remaining = 0;
    if (remaining > MAX_TIMER_DELAY) remaining = MAX_TIMER_DELAY;
    refreshTarget = target;
    refreshTimer = global.setTimeout(onRefreshTimer, remaining);
    return remaining;
  }

  function scheduleRefreshTimer(nowMs) {
    var now = isFinite(nowMs) ? Number(nowMs) : Date.now();
    var payload = currentPayload();
    if (!payload) return armRefreshTimer(null, now);
    var next = nextRefreshTime(payload, {
      now: now,
      used: readMap(USED_KEY),
      resetHours: taskResetHours(payload)
    });
    return armRefreshTimer(next, now);
  }

  function onRefreshTimer() {
    refreshTimer = null;
    var nowMs = Date.now();
    if (refreshTarget !== null && nowMs < refreshTarget) {
      /* 상한 분할 등으로 경계 전에 깨어났으면 남은 시간만큼 다시 겁니다. */
      var target = refreshTarget;
      refreshTarget = null;
      armRefreshTimer(target, nowMs);
      return;
    }
    refreshTarget = null;
    var nowDate = new Date(nowMs);
    refreshTodayTiles(nowDate); /* ① 오늘 타일 먼저 */
    renderQuickChips(nowDate);  /* ② 타일 숫자를 읽어 칩 재계산 */
    scheduleRefreshTimer(nowMs);
  }

  function refresh() {
    renderRanking();
    syncGamesFirst();
    renderQuickChips();
    scheduleRefreshTimer(Date.now());
  }
  global.NEXA_HOME.refresh = refresh;

  /* ---------- 실시간 동기화 ---------- */
  function onStorage(event) {
    var key = event && event.key;
    if (key && key !== FAV_KEY && key !== VISIT_KEY && key !== SEARCH_KEY &&
        key !== USED_KEY && key !== TASKS_KEY && key !== SORT_KEY) return;
    refresh();
  }
  /* 정렬 버튼을 누른 직후(genre.js 가 먼저 정렬한 뒤) 기본 정렬이면 개인화 순서를 바로 다시 적용합니다.
     이름순·최신순이면 syncGamesFirst 안에서 순서를 건드리지 않습니다. */
  function onSortClick(event) {
    var node = event && event.target;
    while (node && node !== document.body) {
      if (node.getAttribute && node.getAttribute("data-game-sort") !== null) {
        syncGamesFirst();
        return;
      }
      node = node.parentNode;
    }
  }
  function onVisible() { if (!document.hidden) refresh(); }

  try {
    if (global.addEventListener) {
      global.addEventListener("storage", onStorage);
      global.addEventListener("nexasync:change", refresh);
      global.addEventListener("nexa:favs", refresh);
      global.addEventListener("pageshow", refresh);
      global.addEventListener("focus", refresh);
    }
    if (document.addEventListener) {
      document.addEventListener("visibilitychange", onVisible);
      document.addEventListener("click", onSortClick);
      document.addEventListener("nexa:today", function () {
        renderQuickChips();
        scheduleRefreshTimer(Date.now());
      });
    }
  } catch (error) {}

  refresh();
})(typeof window !== "undefined" ? window : this);
