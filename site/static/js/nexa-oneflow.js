/* NEXA — 068-E 한 화면 흐름 공용 모듈 (calendar · feed · MY)
 *
 * 세 화면이 같은 순서로 동작하도록 공통 조각을 만듭니다.
 *   ① 내 게임 빠른 바(nexa:favs:v1 의 게임만) → ② 오늘 핵심(오늘 요약 · 내 게임 필터 ·
 *      오늘 마감 쿠폰 · 임박 패치·점검) → ③ 본문 목록/체크/이어보기
 *
 * · 저장소는 읽기만 합니다(즐겨찾기 nexa:favs:v1 · 사용 기록 nexa:codes:used).
 * · 쿠폰 판정은 NEXA_CODES.classifyCodeStatus + isEligibleStatus(공식 확인·기한 내) 하나로,
 *   /codes/ · MY 의 기본 미사용 집계와 같은 기준입니다. 사용 완료(nexa:codes:used)는 뺍니다.
 * · 날짜·시각은 모두 KST(UTC+9) 고정. '오늘 마감'은 KST 오늘 안 또는 24시간 안에
 *   끝나는 쿠폰(예: 자정 직후 00:59 마감)을 포함합니다.
 * · 즐겨찾기·사용 기록이 다른 탭에서 바뀌면(nexa-sync 의 nexasync:change, 또는 storage)
 *   구독한 화면이 즉시 다시 그립니다.
 *   nexa-shared-data.js(NEXA_CODES) 와 nexa-sync.js 뒤에 로드합니다.
 */
(function (root) {
  "use strict";
  if (root.NEXA_ONEFLOW) return;

  var FAV_KEY = "nexa:favs:v1";
  var USED_KEY = "nexa:codes:used";
  var READ_KEY = "nexa:feed:read:v1";
  var KST_OFFSET_MS = 9 * 3600000;
  var DAY_MS = 86400000;
  var PATCH_WINDOW_DAYS = 14;

  /* 즐겨찾기 slug → 표시 이름·허브 경로·캘린더 키·쿠폰 게임 키 */
  var GAMES = {
    "lol":            { name: "리그 오브 레전드", short: "LoL",    href: "/lol/",           cal: "lol" },
    "pokemon":        { name: "포켓몬 챔피언스", short: "포켓몬",  href: "/pokemon/",       cal: "pokemon",     code: "pokemon" },
    "tft":            { name: "전략적 팀 전투",   short: "TFT",    href: "/tft/",           cal: "tft" },
    "silver-palace":  { name: "실버 팰리스",     short: "실팰",   href: "/silver-palace/", cal: "silver",      code: "silver" },
    "ananta":         { name: "무한대(ANANTA)",  short: "ANANTA", href: "/ko/ananta/",     cal: "ananta" },
    "palworld-mobile":{ name: "팰월드 모바일",   short: "팰월드", href: "/ko/palworld-mobile/" },
    "wuwa":           { name: "명조",            short: "명조",   href: "/wuwa/",          cal: "wuwa",        code: "wuwa" },
    "genshin":        { name: "원신",            short: "원신",   href: "/genshin/",       cal: "genshin",     code: "genshin" },
    "starrail":       { name: "붕괴: 스타레일", short: "스타레일", href: "/starrail/",     cal: "starrail",    code: "starrail" },
    "gta-6":          { name: "GTA 6",           short: "GTA 6",  href: "/ko/gta-6/" },
    "arc-raiders":    { name: "아크 레이더스",   short: "아크",   href: "/arc-raiders/" },
    "dednet":         { name: "PUBG: DED.NET",   short: "DED.NET", href: "/ko/dednet/" },
    "maplestory":     { name: "메이플스토리",    short: "메이플", href: "/maplestory/" },
    "sts2":           { name: "슬레이더 스파이어 2", short: "슬더스2", href: "/sts2/" }
  };
  var TOOL_SLUGS = { codes: true, calendar: true, feed: true, my: true };
  var CODE_LABEL = {
    silver: "실버 팰리스", genshin: "원신", wuwa: "명조", starrail: "스타레일", pokemon: "포켓몬 챔피언스"
  };
  var CODE_ORDER = ["silver", "genshin", "wuwa", "starrail", "pokemon"];
  var CODE_TO_SLUG = { silver: "silver-palace", genshin: "genshin", wuwa: "wuwa", starrail: "starrail", pokemon: "pokemon" };

  /* 임박 패치·점검 — calendar EVENTS(2026-12-21 16:00 KST 재확인)의 패치·점검 일정과 같은 값입니다.
     날짜만 공지된 일정(start 에 T 없음)은 시각 미공지로 표시합니다. */
  var PATCH_SCHEDULE = [
    { id: "w-maint", slug: "wuwa",     g: "wuwa",     type: "maint", game: "명조",     name: "명조 4.0",      action: "점검",
      start: "2026-12-22T05:00", end: "2026-12-22T12:00", note: "보상 별의 소리 300·결정 용제 2" },
    { id: "s-maint", slug: "starrail", g: "starrail", type: "maint", game: "스타레일", name: "스타레일 4.8",   action: "점검",
      start: "2026-12-23T07:00", end: "2026-12-23T12:00", note: "정확 시각 공식 미공지" },
    { id: "t-next",  slug: "tft",      g: "tft",      type: "patch", game: "TFT",      name: "TFT 다음",      action: "패치",
      start: "2027-01-06", note: "시각 미공지" },
    { id: "l-next",  slug: "lol",      g: "lol",      type: "patch", game: "LoL",      name: "LoL 27.1",      action: "패치",
      start: "2027-01-07", note: "시각 미공지" }
  ];

  function hasOwn(obj, key) { return !!obj && Object.prototype.hasOwnProperty.call(obj, key); }
  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function readRaw(key) {
    try { return root && root.localStorage ? root.localStorage.getItem(key) : null; }
    catch (e) { return null; }
  }
  function trimBase(base) {
    var s = String(base || "");
    if (s === "/" ) return "";
    return s.replace(/\/+$/, "");
  }
  function kstParts(ms) {
    var d = new Date(ms + KST_OFFSET_MS);
    return {
      y: d.getUTCFullYear(), m: pad(d.getUTCMonth() + 1), d: pad(d.getUTCDate()),
      h: pad(d.getUTCHours()), mi: pad(d.getUTCMinutes()), dow: d.getUTCDay()
    };
  }
  var DOW_KO = ["일", "월", "화", "수", "목", "금", "토"];

  /* ---------- 즐겨찾기 (nexa:favs:v1) — 게임만, 도구·옛 slug 제외 ---------- */
  function readFavSlugs() {
    var raw = readRaw(FAV_KEY);
    if (!raw) return [];
    var arr;
    try { arr = JSON.parse(raw); } catch (e) { return []; }
    if (!Array.isArray(arr)) return [];
    var out = [], seen = {};
    for (var i = 0; i < arr.length; i++) {
      var it = arr[i];
      var slug = typeof it === "string" ? it : (it && typeof it.slug === "string" ? it.slug : "");
      slug = String(slug || "").trim();
      if (!slug || seen[slug]) continue;
      seen[slug] = true;
      if (TOOL_SLUGS[slug] || !hasOwn(GAMES, slug)) continue;
      out.push(slug);
    }
    return out;
  }
  function favCountAll() {
    var raw = readRaw(FAV_KEY);
    if (!raw) return 0;
    var arr;
    try { arr = JSON.parse(raw); } catch (e) { return 0; }
    if (!Array.isArray(arr)) return 0;
    var seen = {}, n = 0;
    for (var i = 0; i < arr.length; i++) {
      var it = arr[i];
      var slug = typeof it === "string" ? it : (it && typeof it.slug === "string" ? it.slug : "");
      slug = String(slug || "").trim();
      if (!slug || seen[slug]) continue;
      seen[slug] = true;
      if (hasOwn(GAMES, slug) || TOOL_SLUGS[slug]) n += 1;
    }
    return n;
  }

  /* ---------- 사용 기록 (nexa:codes:used) ---------- */
  function readUsed() {
    var api = root && root.NEXA_CODES;
    var raw = readRaw(USED_KEY);
    if (api && typeof api.normalizeUsed === "function") return api.normalizeUsed(raw);
    if (!raw) return {};
    try {
      var val = JSON.parse(raw);
      if (Array.isArray(val)) { var m = {}; for (var i = 0; i < val.length; i++) if (val[i]) m[val[i]] = true; return m; }
      return val && typeof val === "object" ? val : {};
    } catch (e) { return {}; }
  }
  function readReadMap() {
    var raw = readRaw(READ_KEY);
    if (!raw) return {};
    try {
      var v = JSON.parse(raw);
      return v && typeof v === "object" && !Array.isArray(v) ? v : {};
    } catch (e) { return {}; }
  }
  function unreadCount() {
    var read = readReadMap(), n = 0;
    var keys = Object.keys(read);
    for (var i = 0; i < keys.length; i++) if (read[keys[i]]) n += 1;
    return n;
  }

  /* ---------- 오늘 마감 쿠폰 ---------- */
  function shortReward(text) {
    var s = String(text || "").trim();
    if (!s) return "";
    var parts = s.split(/\s*·\s*/);
    var head = parts.slice(0, 2).join(" · ");
    if (parts.length > 2) head += " …";
    if (head.length > 40) head = head.slice(0, 39) + "…";
    return head;
  }
  function todayCoupons(nowDate, opts) {
    var api = root && root.NEXA_CODES;
    if (!api || !Array.isArray(api.active)) return [];
    var now = nowDate || new Date();
    var options = opts || {};
    var favs = options.favSlugs || readFavSlugs();
    var favSet = {};
    for (var f = 0; f < favs.length; f++) {
      var gm = GAMES[favs[f]];
      if (gm && gm.code) favSet[gm.code] = true;
    }
    if (!options.favSlugs) {
      /* 즐겨찾기에 도구만 있으면 쿠폰 대상 게임이 없습니다. */
    }
    var used = options.used || readUsed();
    /* 080: 코드 센터의 ‘만료됨’ 제보(nexa:codes:reportedExpired) 코드는 오늘 마감 쿠폰에서도 뺍니다. */
    var reported = options.reported;
    if (reported === undefined) {
      try { reported = (api && typeof api.loadReportedExpired === "function") ? api.loadReportedExpired() : {}; } catch (e) { reported = {}; }
    }
    var nowMs = now.getTime();
    var today = kstParts(nowMs);
    var todayKey = today.y + "-" + today.m + "-" + today.d;
    var out = [];
    for (var i = 0; i < api.active.length; i++) {
      var c = api.active[i];
      if (!c || !c.g || !c.code) continue;
      if (!favSet[c.g]) continue;
      if (used[c.g + ":" + c.code]) continue;
      if (reported && reported[c.g + ":" + c.code]) continue;
      var status = typeof api.classifyCodeStatus === "function" ? api.classifyCodeStatus(c, now) : "unverified";
      var eligible = typeof api.isEligibleStatus === "function" ? api.isEligibleStatus(status) : status === "official_active";
      if (!eligible) continue;
      var info = typeof api.expiryInfo === "function" ? api.expiryInfo(c, now) : null;
      if (!info || info.expired) continue;
      var exact = typeof api.exactOf === "function" ? api.exactOf(c) : null;
      var hours = exact ? (exact.getTime() - nowMs) / 3600000 : null;
      var isToday = (info.dday === 0) || (hours !== null && hours <= 24);
      if (!isToday) continue;
      var left, when;
      if (exact) {
        var p = kstParts(exact.getTime());
        var hm = p.h + ":" + p.mi;
        left = hours <= 0 ? "곧 마감" : (typeof api.durationKo === "function" ? api.durationKo(exact.getTime() - nowMs) + " 남음" : "오늘 마감");
        when = ((p.y + "-" + p.m + "-" + p.d) === todayKey ? "오늘 " : (p.m + "-" + p.d + " ")) + hm + " 마감";
      } else {
        left = "오늘 마감";
        when = "시각 미공지";
      }
      var sortAt = typeof api.sortTime === "function" ? api.sortTime(c, now) : Infinity;
      out.push({
        code: c, info: info, status: status, id: c.g + ":" + c.code,
        slug: CODE_TO_SLUG[c.g] || "", sortAt: sortAt,
        left: left, when: when, exact: exact ? exact.getTime() : null,
        rewardShort: shortReward(c.reward)
      });
    }
    out.sort(function (a, b) {
      if (a.sortAt !== b.sortAt) return a.sortAt - b.sortAt;
      var oa = CODE_ORDER.indexOf(a.code.g), ob = CODE_ORDER.indexOf(b.code.g);
      if (oa !== ob) return oa - ob;
      return a.code.code < b.code.code ? -1 : (a.code.code > b.code.code ? 1 : 0);
    });
    return out;
  }
  function couponHref(c, base) {
    return trimBase(base) + "/codes/?game=" + encodeURIComponent(c.g) + "&code=" + encodeURIComponent(c.code);
  }
  function couponsHtml(items, opts) {
    if (!items || !items.length) return "";
    var options = opts || {};
    var base = trimBase(options.base || "");
    var rows = "";
    for (var i = 0; i < items.length; i++) {
      var it = items[i], c = it.code;
      rows += '<li><a class="of-coupon" href="' + esc(couponHref(c, base)) + '" data-of-coupon="' + esc(it.id || (c.g + ":" + c.code)) + '" data-code-game="' + esc(c.g) + '">' +
        '<span class="of-coupon-top">' +
          '<span class="of-tag" data-g="' + esc(c.g) + '">' + esc(CODE_LABEL[c.g] || c.label || c.g) + '</span>' +
          '<span class="of-left">' + esc(it.left) + '</span>' +
          '<span class="of-arrow" aria-hidden="true">→</span>' +
        '</span>' +
        '<b class="of-code mono">' + esc(c.code) + '</b>' +
        '<span class="of-when">' + esc(it.when) + (it.rewardShort ? ' · ' + esc(it.rewardShort) : '') + '</span>' +
      '</a></li>';
    }
    return '<div class="of-sub-head"><h3>오늘 마감 쿠폰</h3><span class="of-count">' + items.length + '개</span>' +
      '<a class="of-sub-link" href="' + esc(base + "/codes/") + '">쿠폰 센터 →</a></div>' +
      '<ul class="of-list">' + rows + '</ul>';
  }

  /* ---------- 임박 패치·점검 ---------- */
  function parseKst(str) {
    var s = String(str || "");
    if (!s) return null;
    var d = new Date(s.indexOf("T") > -1 ? s + ":00+09:00" : s + "T00:00:00+09:00");
    return isNaN(d.getTime()) ? null : d;
  }
  function ddayNum(ms, nowMs) {
    var a = Math.floor((ms + KST_OFFSET_MS) / DAY_MS);
    var b = Math.floor((nowMs + KST_OFFSET_MS) / DAY_MS);
    return a - b;
  }
  function urgentPatches(nowDate, opts) {
    var now = nowDate || new Date();
    var nowMs = now.getTime();
    var options = opts || {};
    var favs = options.favSlugs !== undefined ? options.favSlugs : readFavSlugs();
    var favSet = {};
    for (var f = 0; f < favs.length; f++) favSet[favs[f]] = true;
    var windowDays = options.days === undefined ? PATCH_WINDOW_DAYS : options.days;
    var max = options.limit === undefined ? 3 : options.limit;
    var base = trimBase(options.base || "");
    var candidates = [];
    var sawFavMatch = false;
    for (var i = 0; i < PATCH_SCHEDULE.length; i++) {
      var it = PATCH_SCHEDULE[i];
      var start = parseKst(it.start);
      if (!start) continue;
      var startMs = start.getTime();
      var endMs = it.end ? parseKst(it.end).getTime() : (String(it.start).indexOf("T") > -1 ? startMs : startMs + DAY_MS - 1);
      if (nowMs >= endMs) continue;
      var running = nowMs >= startMs;
      var dd = ddayNum(startMs, nowMs);
      if (!running && dd > windowDays) continue;
      var favMatch = !!favSet[it.slug];
      if (favMatch) sawFavMatch = true;
      var sp = kstParts(startMs);
      var hm = sp.h + ":" + sp.mi;
      var when;
      if (String(it.start).indexOf("T") === -1) {
        when = sp.m + "-" + sp.d + "(" + DOW_KO[sp.dow] + ") " + (it.note || "시각 미공지");
      } else {
        when = sp.m + "-" + sp.d + "(" + DOW_KO[sp.dow] + ") " + hm;
        if (it.end && String(it.end).indexOf("T") > -1) {
          var ep = kstParts(parseKst(it.end).getTime());
          when += "~" + ep.h + ":" + ep.mi;
        }
        if (it.note) when += " · " + it.note;
      }
      var g = GAMES[it.slug] || { href: "/", short: it.game, name: it.game };
      candidates.push({
        id: it.id, slug: it.slug, g: it.g, type: it.type, game: it.game,
        name: it.name || it.title, title: (it.name || it.title) + " " + (it.action || (it.type === "maint" ? "점검" : "패치")),
        start: it.start, startMs: startMs, endMs: endMs, running: running, dday: dd,
        favMatch: favMatch, when: when, href: base + (g.href || "/"),
        ddayText: running ? "진행 중" : (dd === 0 ? "오늘" : "D-" + dd),
        urgency: running || dd <= 1 ? "urgent" : (dd <= 2 ? "soon" : (dd === 0 ? "today" : ""))
      });
    }
    var scopeAll = favs.length === 0 || !sawFavMatch;
    var picked = scopeAll ? candidates : candidates.filter(function (x) { return x.favMatch; });
    picked.sort(function (a, b) { return a.startMs - b.startMs; });
    picked = picked.slice(0, max);
    for (var k = 0; k < picked.length; k++) picked[k].scopeAll = scopeAll;
    return picked;
  }
  function patchesHtml(items, opts) {
    if (!items || !items.length) return "";
    var options = opts || {};
    var base = trimBase(options.base || "");
    var rows = "";
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      rows += '<li><a class="of-patch" href="' + esc(it.href) + '" data-of-patch="' + esc(it.id) + '">' +
        '<span class="of-dday" data-u="' + esc(it.urgency || "") + '">' + esc(it.ddayText) + '</span>' +
        '<span class="of-patch-main">' +
          '<span class="of-patch-top">' +
            '<span class="of-ptag" data-t="' + esc(it.type) + '">' + (it.type === "maint" ? "점검" : "패치") + '</span>' +
            '<b class="of-patch-title">' + esc(it.name || it.title) + '</b>' +
          '</span>' +
          '<span class="of-patch-when">' + esc(it.when) + '</span>' +
        '</span>' +
        '<span class="of-arrow" aria-hidden="true">→</span>' +
      '</a></li>';
    }
    var scopeNote = options.scopeLabel ? ' ' + esc(options.scopeLabel) : '';
    return '<div class="of-sub-head"><h3>임박 패치·점검</h3><span class="of-count">' + items.length + '개' + scopeNote + '</span>' +
      '<a class="of-sub-link" href="' + esc(base + "/calendar/") + '">캘린더 →</a></div>' +
      '<ul class="of-list">' + rows + '</ul>';
  }

  /* ---------- 상단 내 게임 빠른 바 ---------- */
  function gameBarHtml(opts) {
    var options = opts || {};
    var base = trimBase(options.base || "");
    var favs = options.favSlugs || readFavSlugs();
    var active = options.active || "all";
    if (!favs.length) {
      return '<p class="of-empty">내 게임을 고르면 여기에 빠르게 모여요.</p>' +
        '<a class="of-bigbtn" href="' + esc(base + "/my/") + '">내 게임 고르기 →</a>';
    }
    var html = '<button type="button" class="of-gbtn of-gbtn--all" data-of-game="all" aria-pressed="' +
      (active === "all" ? "true" : "false") + '">전체</button>';
    for (var i = 0; i < favs.length; i++) {
      var slug = favs[i];
      var g = GAMES[slug];
      if (!g) continue;
      html += '<button type="button" class="of-gbtn" data-of-game="' + esc(slug) + '" aria-pressed="' +
        (active === slug ? "true" : "false") + '" title="' + esc(g.name) + '">' + esc(g.short) + '</button>';
    }
    return html;
  }

  /* ---------- 전체 / 내 게임 세그먼트 ---------- */
  function scopeHtml(opts) {
    var options = opts || {};
    var value = options.value === "fav" ? "fav" : "all";
    var favCount = options.favCount === undefined ? readFavSlugs().length : options.favCount;
    var allCount = options.allCount;
    var allLabel = options.allLabel || "전체";
    var favLabel = options.favLabel || "내 게임";
    var disabled = favCount === 0;
    return '<button type="button" class="of-scope-btn" data-of-scope="all" aria-pressed="' +
        (value === "all" ? "true" : "false") + '">' + esc(allLabel) +
        (allCount === undefined || allCount === null ? "" : ' <small>' + esc(allCount) + '</small>') + '</button>' +
      '<button type="button" class="of-scope-btn" data-of-scope="fav" aria-pressed="' +
        (value === "fav" ? "true" : "false") + '"' +
        (disabled ? ' disabled aria-disabled="true"' : "") + '>' + esc(favLabel) + ' <small>' + esc(favCount) + '</small></button>';
  }

  /* ---------- 하단 한 손 이동 바 ---------- */
  var DOCK_ICONS = {
    home: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9.5V21h14V9.5"/></svg>',
    calendar: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M8 3v4M16 3v4M3 10h18"/></svg>',
    feed: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h10"/></svg>',
    my: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/></svg>',
    codes: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 9V7a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-2a2 2 0 0 0 0-4Z"/><path d="M9 9v6M15 9v6"/></svg>'
  };
  function dockHtml(opts) {
    var options = opts || {};
    var base = trimBase(options.base || "");
    var page = options.page || "";
    var items = [
      { id: "home", label: "홈", href: base + "/ko/" },
      { id: "calendar", label: "일정", href: base + "/calendar/" },
      { id: "feed", label: "피드", href: base + "/feed/" },
      { id: "my", label: "MY", href: base + "/my/" },
      { id: "codes", label: "코드", href: base + "/codes/" }
    ];
    var html = "";
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var cur = it.id === page || (page === "home" && it.id === "home");
      html += '<a href="' + esc(it.href) + '"' + (cur ? ' aria-current="page"' : "") + '>' +
        DOCK_ICONS[it.id] + '<span>' + esc(it.label) + '</span></a>';
    }
    return html;
  }

  /* ---------- 동기화 ---------- */
  var listeners = [];
  var bound = false;
  function subscribe(fn) { if (typeof fn === "function") listeners.push(fn); }
  function notify() {
    var list = listeners.slice();
    for (var i = 0; i < list.length; i++) {
      try { list[i](); } catch (e) {
        if (root.console && root.console.error) root.console.error("[NEXA_ONEFLOW]", e);
      }
    }
  }
  function bindSync() {
    if (bound) return;
    bound = true;
    var keys = [FAV_KEY, USED_KEY, READ_KEY];
    if (root.NexaSync && root.addEventListener) {
      root.addEventListener("nexasync:change", function (e) {
        var k = e && e.detail && e.detail.key;
        if (!k || keys.indexOf(k) !== -1) notify();
      });
      root.addEventListener("storage", function (e) {
        if (e && e.key === READ_KEY) notify();
      });
    } else if (root.addEventListener) {
      root.addEventListener("storage", function (e) {
        if (!e || e.key === null || e.key === undefined || keys.indexOf(e.key) !== -1) notify();
      });
    }
    if (root.addEventListener) {
      root.addEventListener("pageshow", notify);
      root.addEventListener("focus", notify);
    }
    if (typeof document !== "undefined" && document.addEventListener) {
      document.addEventListener("visibilitychange", function () {
        if (document.visibilityState === "hidden" || document.hidden === true) return;
        notify();
      });
    }
  }
  bindSync();

  root.NEXA_ONEFLOW = {
    version: "1.0.0",
    favKey: FAV_KEY, usedKey: USED_KEY, readKey: READ_KEY,
    games: GAMES, patchSchedule: PATCH_SCHEDULE,
    readFavSlugs: readFavSlugs,
    favCountAll: favCountAll,
    readUsed: readUsed,
    readReadMap: readReadMap,
    unreadCount: unreadCount,
    todayCoupons: todayCoupons,
    couponsHtml: couponsHtml,
    urgentPatches: urgentPatches,
    patchesHtml: patchesHtml,
    gameBarHtml: gameBarHtml,
    scopeHtml: scopeHtml,
    dockHtml: dockHtml,
    subscribe: subscribe,
    notify: notify
  };
  if (typeof module !== "undefined" && module.exports) module.exports = root.NEXA_ONEFLOW;
})(typeof window !== "undefined" ? window : this);
