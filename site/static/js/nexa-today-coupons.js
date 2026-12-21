/* NEXA — 오늘 마감 쿠폰 카드 (063-E) — calendar · feed · MY 공용 모듈
 *
 * · 즐겨찾기 게임(nexa:favs:v1) 중 오늘(KST 당일) 마감되는 공식 확인(official_active)·
 *   미사용 쿠폰만 모읍니다. 상태 판정은 NEXA_CODES.classifyCodeStatus ·
 *   NEXA_CODES.isEligibleStatus 하나로, /codes/·MY·홈의 기본 미사용 집계
 *   (getEligibleCodes · summarize.urgent)와 같은 기준입니다.
 *   미검증(unverified)·확인 중(verifying_expiry)·사용 성공 제보(user_reported_success)
 *   뿐이면 카드를 숨기고, 공식 코드와 섞여 있으면 공식 미사용분만 셉니다.
 * · 이미 사용 완료로 체크한 쿠폰(nexa:codes:used)은 뺍니다.
 * · 마감 시각이 빠른 순(남은 시간이 적은 순)으로 정렬합니다.
 *     정확 시각(expireAt/ends) → 그 시각, 날짜만(expireDate/ends 날짜) → 그날 23:59:59 KST.
 * · 0건이면 카드를 숨기고 내용을 비워 빈 공간을 남기지 않습니다.
 * · 카드 안 각 쿠폰은 쿠폰 센터(/codes/?game=…&code=…)로 이동하는 링크입니다.
 * · 다른 탭/창에서 즐겨찾기·사용 기록이 바뀌거나 탭으로 돌아오면
 *   nexa-sync.js(storage·focus·pageshow·visibilitychange) 로 즉시 다시 그립니다.
 *   nexa-sync.js 가 없으면 storage 이벤트로 같은 동작을 합니다.
 * · 다음 KST 자정(00:00:00)과 가장 가까운 정확한 만료 시각에 맞춰 setTimeout 을 예약합니다.
 *   표시 중인 쿠폰이 있으면 최대 60초마다 깨어 남은 시간 문구를 갱신하고, 목록이 바뀌는 모든
 *   경로(render·refresh·NexaSync·storage·pageshow·visibilitychange·focus)에서 기존 예약을
 *   취소하고 다시 계산합니다. 한 번의 setTimeout 지연은 32비트 상한(2,147,483,647ms)을 넘지 않습니다.
 * · 이 파일은 저장소에 쓰지 않고 읽기만 합니다. 서버로 보내는 값도 없습니다.
 * · nexa-shared-data.js(NEXA_CODES) 보다 뒤에, nexa-sync.js 뒤에 로드합니다.
 */
(function (root) {
  "use strict";

  var FAV_KEY = "nexa:favs:v1";
  var USED_KEY = "nexa:codes:used";
  var KST_OFFSET_MS = 9 * 3600000;
  var DAY_MS = 24 * 3600000;
  /* setTimeout 은 32비트 부호 있는 정수(ms)까지만 지연을 받습니다. 넘으면 즉시 실행되거나 잘리므로
     한 번에 이 상한까지만 기다렸다가 깨어나 다시 계산·예약합니다. */
  var MAX_TIMEOUT_MS = 2147483647;
  /* 표시 중인 쿠폰이 있으면 "49분 남음" 같은 문구가 분 단위로 바뀌므로 최대 60초마다 깨어 갱신합니다. */
  var HEARTBEAT_MS = 60000;

  /* 쿠폰 데이터의 게임 태그(g) ↔ MY·홈 즐겨찾기 slug */
  var GAME_SLUG = {
    silver: "silver-palace",
    genshin: "genshin",
    wuwa: "wuwa",
    starrail: "starrail",
    pokemon: "pokemon"
  };
  var SLUG_GAME = {};
  var GAME_LABEL = {
    silver: "실버 팰리스",
    genshin: "원신",
    wuwa: "명조",
    starrail: "스타레일",
    pokemon: "포켓몬 챔피언스"
  };
  for (var _g in GAME_SLUG) {
    if (Object.prototype.hasOwnProperty.call(GAME_SLUG, _g)) SLUG_GAME[GAME_SLUG[_g]] = _g;
  }
  /* 카드에는 공식 확인(official_active)만 들어가므로 일반적으로 상태 배지는 표시되지 않습니다.
     (다른 상태가 들어올 때를 위한 짧은 라벨 — NEXA_CODES.states 와 같은 이름) */
  var STATE_LABEL = {
    user_reported_success: "제보",
    unverified: "미검증",
    verifying_expiry: "확인 중"
  };

  function codesApi() {
    return root && root.NEXA_CODES ? root.NEXA_CODES : null;
  }
  function hasOwn(obj, key) {
    return !!obj && Object.prototype.hasOwnProperty.call(obj, key);
  }
  function readRaw(key) {
    try {
      return root && root.localStorage ? root.localStorage.getItem(key) : null;
    } catch (e) { return null; }
  }
  function pad(n) { return (n < 10 ? "0" : "") + n; }
  function esc(s) {
    return String(s == null ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  /* ---------- 타이머 예약 ---------- */

  /* 다음 KST 자정(00:00:00.000)의 epoch ms — 항상 nowMs 보다 미래입니다. (KST 는 일광절약 변경이 없습니다.) */
  function nextKstMidnightMs(nowMs) {
    var shifted = nowMs + KST_OFFSET_MS;
    var dayStart = Math.floor(shifted / DAY_MS) * DAY_MS;
    return dayStart + DAY_MS - KST_OFFSET_MS;
  }

  /* 표시 중인 쿠폰 중 가장 가까운 정확한 만료 시각(epoch ms). 없으면 null.
     날짜만 있는(시각 미공지) 쿠폰은 그날 23:59:59.999 KST 까지 유효하고 다음 KST 자정에 빠지므로 자정 예약이 맡습니다. */
  function nearestExactExpiryMs(items, nowMs) {
    var api = codesApi();
    if (!api || typeof api.exactOf !== "function" || !items) return null;
    var best = null;
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var code = it && it.code ? it.code : it;
      var exact = api.exactOf(code);
      if (!exact) continue;
      var ms = exact.getTime();
      if (!(ms > nowMs)) continue;
      if (best === null || ms < best) best = ms;
    }
    return best;
  }

  /* 다음에 깨어날 때까지의 지연(ms) = min(다음 KST 자정, 가장 가까운 정확한 만료 시각, 표시 중이면 now + 60초).
     nowMs 이후로는 항상 양수이며 32비트 상한을 넘지 않게 자릅니다. */
  function computeWakeDelay(nowMs, items) {
    var next = nextKstMidnightMs(nowMs);
    var expiry = nearestExactExpiryMs(items, nowMs);
    if (expiry !== null && expiry < next) next = expiry;
    if (items && items.length) {
      var beat = nowMs + HEARTBEAT_MS;
      if (beat < next) next = beat;
    }
    var delay = next - nowMs;
    if (!(delay > 0)) delay = 1;
    if (delay > MAX_TIMEOUT_MS) delay = MAX_TIMEOUT_MS;
    return delay;
  }

  function clearWakeTimer(instance) {
    if (instance._timer !== null && instance._timer !== undefined &&
        root && typeof root.clearTimeout === "function") {
      root.clearTimeout(instance._timer);
    }
    instance._timer = null;
    instance._timerAt = null;
  }

  /* 항상 기존 예약을 취소한 뒤 한 번만 다시 예약합니다 — 중복 실행·중복 타이머가 남지 않습니다. */
  function scheduleWake(instance, nowMs, items) {
    clearWakeTimer(instance);
    if (!root || typeof root.setTimeout !== "function") return;
    var delay = computeWakeDelay(nowMs, items);
    instance._timerAt = nowMs + delay;
    instance._timer = root.setTimeout(function () {
      instance._timer = null;
      instance._timerAt = null;
      try { instance.render(); } catch (e) {}
    }, delay);
  }

  /* ---------- 저장값 읽기 (읽기 전용) ---------- */

  /* nexa:favs:v1 — MY의 ★ 목록. [{slug, …}] 배열(또는 slug 문자열 배열)에서 slug만 꺼냅니다. */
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
      out.push(slug);
    }
    return out;
  }

  function readUsed() {
    var api = codesApi();
    var raw = readRaw(USED_KEY);
    if (api && typeof api.normalizeUsed === "function") return api.normalizeUsed(raw);
    if (!raw) return {};
    try {
      var val = JSON.parse(raw);
      if (Array.isArray(val)) {
        var map = {};
        for (var i = 0; i < val.length; i++) if (val[i]) map[val[i]] = true;
        return map;
      }
      return val && typeof val === "object" ? val : {};
    } catch (e) { return {}; }
  }

  function favGameSet(slugs) {
    var set = {};
    for (var i = 0; i < slugs.length; i++) {
      var slug = String(slugs[i] || "");
      if (hasOwn(SLUG_GAME, slug)) set[SLUG_GAME[slug]] = true;
    }
    return set;
  }

  /* ---------- 판정 ---------- */

  /* 오늘(KST 당일) 마감인가? — 만료되지 않았고, 만료일(KST)이 오늘인 경우만 참.
     정확 시각은 지금 시각보다 뒤여야 합니다. 날짜만 있는 코드는 그날 23:59:59 KST 까지가 오늘입니다. */
  function isExpiringToday(code, info, nowDate) {
    if (!code || !info || info.expired) return false;
    if (info.dday === null || info.dday === undefined) return false;
    if (Number(info.dday) !== 0) return false;
    var api = codesApi();
    var now = nowDate || new Date();
    var exact = api && typeof api.exactOf === "function" ? api.exactOf(code) : null;
    if (exact && exact.getTime() <= now.getTime()) return false;
    return true;
  }

  /* 보상 문구를 짧게 — 앞 두 항목만 남기고 나머지는 … */
  function shortReward(text) {
    var s = String(text || "").trim();
    if (!s) return "";
    var parts = s.split(/\s*·\s*/);
    var head = parts.slice(0, 2).join(" · ");
    if (parts.length > 2) head += " …";
    if (head.length > 44) head = head.slice(0, 43) + "…";
    return head;
  }

  /* 마감 표기 — 왼쪽 배지(남은 시간) + 오른쪽 문구(시각) */
  function deadlineParts(code, info, nowDate) {
    var api = codesApi();
    var now = nowDate || new Date();
    var exact = api && typeof api.exactOf === "function" ? api.exactOf(code) : null;
    if (exact && !info.expired) {
      var d = new Date(exact.getTime() + KST_OFFSET_MS);
      var hm = pad(d.getUTCHours()) + ":" + pad(d.getUTCMinutes());
      var ms = exact.getTime() - now.getTime();
      var left;
      if (ms <= 0) left = "0분";
      else if (api && typeof api.durationKo === "function") left = api.durationKo(ms);
      else left = "";
      return { left: left ? left + " 남음" : "오늘 마감", when: "오늘 " + hm + " 마감", kind: "exact" };
    }
    return { left: "오늘 마감", when: "시각 미공지", kind: "date" };
  }

  /* ---------- 목록 ---------- */

  /* 즐겨찾기 게임 · 오늘(KST) 마감 · 공식 확인(official_active) · 미사용 쿠폰을 마감 임박 순으로 돌려줍니다.
     공식 확인 전 상태(미검증·확인 중·사용 성공 제보)만 있으면 빈 목록 → 카드를 숨깁니다.
     opts.codes / opts.used / opts.favSlugs 는 테스트·검증용 덮어쓰기입니다. */
  function list(nowDate, opts) {
    var api = codesApi();
    if (!api || !Array.isArray(api.active)) return [];
    var now = nowDate || new Date();
    var options = opts || {};
    var codes = options.codes || api.active;
    var used = options.used || readUsed() || {};
    var favSlugs = options.favSlugs || readFavSlugs();
    var favGames = favGameSet(favSlugs);
    var order = Array.isArray(api.order) ? api.order : [];
    var out = [];
    for (var i = 0; i < codes.length; i++) {
      var c = codes[i];
      if (!c || !c.g || !c.code) continue;
      if (!favGames[c.g]) continue;
      var id = c.g + ":" + c.code;
      if (used[id]) continue;
      var status = typeof api.classifyCodeStatus === "function"
        ? api.classifyCodeStatus(c, now) : "unverified";
      /* 공식 확인(official_active)만 — /codes/·MY·홈의 getEligibleCodes·summarize.urgent 와 같은 기준.
         만료(expired)·미검증(unverified)·확인 중(verifying_expiry)·사용 성공 제보(user_reported_success)는 제외. */
      var eligible = typeof api.isEligibleStatus === "function"
        ? api.isEligibleStatus(status) : status === "official_active";
      if (!eligible) continue;
      var info = typeof api.expiryInfo === "function" ? api.expiryInfo(c, now) : null;
      if (!info || !isExpiringToday(c, info, now)) continue;
      var at = typeof api.sortTime === "function" ? api.sortTime(c, now) : Infinity;
      out.push({
        code: c, info: info, status: status, sortAt: at, id: id,
        rewardShort: shortReward(c.reward)
      });
    }
    out.sort(function (a, b) {
      if (a.sortAt !== b.sortAt) return a.sortAt - b.sortAt;
      var oa = order.indexOf(a.code.g), ob = order.indexOf(b.code.g);
      if (oa === -1) oa = order.length;
      if (ob === -1) ob = order.length;
      if (oa !== ob) return oa - ob;
      var ca = String(a.code.code), cb = String(b.code.code);
      return ca < cb ? -1 : (ca > cb ? 1 : 0);
    });
    return out;
  }

  /* 쿠폰 센터 링크 — 해당 게임 칩 + 코드 검색으로 바로 이어집니다. */
  function hrefFor(code, baseHref) {
    var base = String(baseHref || "/codes/").split("#")[0].split("?")[0];
    return base + "?game=" + encodeURIComponent(code.g) + "&code=" + encodeURIComponent(code.code);
  }

  /* ---------- 그리기 ---------- */

  function buildHtml(items, options) {
    var opts = options || {};
    var now = opts.now || new Date();
    var baseHref = opts.baseHref || "/codes/";
    var centerHref = String(baseHref).split("#")[0].split("?")[0];
    var rows = [];
    for (var i = 0; i < items.length; i++) {
      var it = items[i], c = it.code;
      var dl = deadlineParts(c, it.info, now);
      var state = STATE_LABEL[it.status] || "";
      rows.push(
        '<li>' +
          '<a class="nxtc-item" href="' + esc(hrefFor(c, baseHref)) + '"' +
            ' data-code="' + esc(c.code) + '" data-game="' + esc(c.g) + '">' +
            '<span class="nxtc-tagrow">' +
              '<span class="nxtc-gtag" data-g="' + esc(c.g) + '">' + esc(GAME_LABEL[c.g] || c.label || c.g) + '</span>' +
              (state ? '<span class="nxtc-state" data-s="' + esc(it.status) + '">' + esc(state) + '</span>' : '') +
            '</span>' +
            '<span class="nxtc-left" data-k="' + dl.kind + '">' + esc(dl.left) + '</span>' +
            '<b class="nxtc-code mono">' + esc(c.code) + '</b>' +
            '<span class="nxtc-when" data-k="' + dl.kind + '">' + esc(dl.when) + '</span>' +
            '<span class="nxtc-reward">' + esc(it.rewardShort || shortReward(c.reward)) + '</span>' +
            '<span class="nxtc-go">코드 보기 →</span>' +
          '</a>' +
        '</li>'
      );
    }
    return '<div class="nxtc-head">' +
        '<h2 class="nxtc-title" id="nxtc-title">오늘 마감 쿠폰</h2>' +
        '<span class="nxtc-count">' + items.length + '개</span>' +
        '<a class="nxtc-all" href="' + esc(centerHref) + '">쿠폰 센터 →</a>' +
      '</div>' +
      '<p class="nxtc-sub">즐겨찾기 게임 · 오늘(KST) 마감</p>' +
      '<ul class="nxtc-list">' + rows.join("") + '</ul>';
  }

  /* 마운트된 카드 인스턴스들 — refresh() 가 모두 다시 그립니다. */
  var mounted = [];

  function bindSync(instance) {
    var render = function () {
      try { instance.render(); } catch (e) {}
    };
    var sync = root && root.NexaSync;
    if (sync && typeof sync.on === "function") {
      /* nexa-sync.js 가 storage · focus · pageshow · visibilitychange 를 모두 받아 알려 줍니다.
         복귀(focus·pageshow·visibilitychange)는 아래 직접 리스너가 같은 이벤트에서 한 번만 그리므로
         NexaSync 의 같은 출처 알림은 건너뛰어 중복 실행하지 않습니다. */
      sync.on([FAV_KEY, USED_KEY], function (change) {
        if (change && (change.source === "focus" || change.source === "pageshow" ||
            change.source === "visibilitychange")) return;
        render();
      });
    } else if (root && typeof root.addEventListener === "function") {
      root.addEventListener("storage", function (event) {
        if (!event || event.key === null || event.key === undefined ||
            event.key === FAV_KEY || event.key === USED_KEY) render();
      });
    }
    if (root && typeof root.addEventListener === "function") {
      root.addEventListener("pageshow", render);
      root.addEventListener("focus", render);
    }
    if (typeof document !== "undefined" && document && typeof document.addEventListener === "function") {
      document.addEventListener("visibilitychange", function () {
        if (document.visibilityState === "hidden" || document.hidden === true) return;
        render();
      });
    }
    /* 타이머는 render() 가 매번 기존 예약을 취소하고 다시 계산합니다(별도 setInterval 없이 이 하나로 통합). */
  }

  function mount(el, options) {
    if (!el) return null;
    var opts = options || {};
    var baseHref = opts.baseHref ||
      (el.getAttribute && el.getAttribute("data-codes-href")) || "/codes/";
    var nowFn = opts.now || function () { return new Date(); };
    var lastSig = null;
    var overrides = {};
    if (opts.codes) overrides.codes = opts.codes;
    if (opts.used) overrides.used = opts.used;
    if (opts.favSlugs) overrides.favSlugs = opts.favSlugs;

    var instance = {
      el: el,
      baseHref: baseHref,
      list: function (nowDate) {
        return list(nowDate || nowFn(), overrides);
      },
      render: function (nowDate) {
        var now = nowDate || nowFn();
        var nowMs = now.getTime();
        var items = list(now, overrides);
        if (!items.length) {
          lastSig = "";
          el.hidden = true;
          el.innerHTML = "";
          if (el.setAttribute) el.setAttribute("data-count", "0");
          scheduleWake(instance, nowMs, items);
          return items;
        }
        var sigParts = [];
        for (var i = 0; i < items.length; i++) {
          var c = items[i].code;
          var dl = deadlineParts(c, items[i].info, now);
          sigParts.push(items[i].id + "|" + dl.left + "|" + dl.when + "|" + items[i].status);
        }
        var sig = sigParts.join("\n");
        if (sig !== lastSig) {
          lastSig = sig;
          el.innerHTML = buildHtml(items, { baseHref: baseHref, now: now });
          el.hidden = false;
          if (el.setAttribute) el.setAttribute("data-count", String(items.length));
        } else if (el.hidden) {
          el.hidden = false;
        }
        scheduleWake(instance, nowMs, items);
        return items;
      },
      destroy: function () {
        clearWakeTimer(instance);
      }
    };
    mounted.push(instance);
    instance.render();
    bindSync(instance);
    return instance;
  }

  function refresh(nowDate) {
    var out = [];
    for (var i = 0; i < mounted.length; i++) {
      try { out.push(mounted[i].render(nowDate)); } catch (e) {}
    }
    return out;
  }

  function autoInit() {
    if (typeof document === "undefined" || !document || typeof document.querySelectorAll !== "function") return;
    var nodes;
    try { nodes = document.querySelectorAll("[data-nxtc-root]"); } catch (e) { return; }
    if (!nodes) return;
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      if (!el) continue;
      if (el.getAttribute && el.getAttribute("data-nxtc-mounted") === "1") continue;
      if (el.setAttribute) el.setAttribute("data-nxtc-mounted", "1");
      mount(el);
    }
  }

  var API = {
    version: "1.2.0",
    favKey: FAV_KEY,
    usedKey: USED_KEY,
    gameSlug: GAME_SLUG,
    gameLabel: GAME_LABEL,
    stateLabel: STATE_LABEL,
    maxTimeoutMs: MAX_TIMEOUT_MS,
    nextKstMidnightMs: nextKstMidnightMs,
    nearestExactExpiryMs: nearestExactExpiryMs,
    computeWakeDelay: computeWakeDelay,
    readFavSlugs: readFavSlugs,
    readUsed: readUsed,
    favGameSet: favGameSet,
    isExpiringToday: isExpiringToday,
    deadlineParts: deadlineParts,
    shortReward: shortReward,
    list: list,
    hrefFor: hrefFor,
    buildHtml: buildHtml,
    mount: mount,
    refresh: refresh,
    autoInit: autoInit
  };

  root.NEXA_TODAY_COUPONS = API;
  if (typeof module !== "undefined" && module.exports) module.exports = API;

  if (typeof document !== "undefined") {
    if (document.readyState === "loading" && typeof document.addEventListener === "function") {
      document.addEventListener("DOMContentLoaded", autoInit);
    } else {
      autoInit();
    }
  }
})(typeof window !== "undefined" ? window : this);
