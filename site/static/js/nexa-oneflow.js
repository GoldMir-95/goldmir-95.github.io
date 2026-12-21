/* NEXA — 068-E 한 화면 흐름 공용 모듈 + 070-E 전 화면 공통(홈 · calendar · feed · MY · codes · 게임 허브)
 *
 * 세 도구 화면이 같은 순서로 동작하도록 공통 조각을 만들고(068-E),
 * 070-E 에서 같은 3종 세트를 홈 · 코드 센터 · 게임 허브까지 이어 붙입니다.
 *   ① 내 게임 빠른 바(nexa:favs:v1 의 게임만) → ② 오늘 핵심(오늘 요약 · 내 게임 필터 ·
 *      오늘 마감 쿠폰 · 임박 패치·점검) → ③ 본문 목록/체크/이어보기
 * · [data-of-universal] 자리가 있는 화면(홈·codes·허브)은 bootUniversal() 이 같은 카드와
 *   하단 이동 바(#of-dock)를 그립니다. 언어는 data-lang(ko/en/zh-Hant)을 따르고,
 *   하단 바의 홈 링크는 언어 prefix(/ko/ · /en/ · /zh-hant/)를 지킵니다.
 * · 다른 탭에서 즐겨찾기·사용 기록이 바뀌면(nexasync:change·storage) 구독 화면이 즉시 다시 그리고,
 *   분 경계·쿠폰 만료 정각·패치 시작·KST 자정에 스스로 다시 그립니다(정각 타이머 선갱신).
 *
 * · 저장소는 읽기만 합니다(즐겨찾기 nexa:favs:v1 · 사용 기록 nexa:codes:used).
 * · 쿠폰 판정은 NEXA_CODES.classifyCodeStatus + isEligibleStatus(공식 확인·기한 내) 하나로,
 *   /codes/ · MY 의 기본 미사용 집계와 같은 기준입니다. 사용 완료(nexa:codes:used)는 뺍니다.
 * · 홈 · codes · 허브 공통 마운트의 마감 쿠폰 범위는 #115 빠른 이동 칩(buildChips)과 같은 규칙입니다:
 *   내 게임에 해당 쿠폰이 있으면 내 게임만(#today-favs), 없거나 즐겨찾기가 비면 전체 기준
 *   (#today-all)으로 전환하고 '전체 기준'(scopeAll)을 표시합니다. 068-E 도구 화면 기본값은 내 게임만.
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
  /* reg: registry 게임(언어별 /{lang}/{slug}/ 주소) — 나머지는 언어 없는 site/extra 허브 */
  var GAMES = {
    "lol":            { name: "리그 오브 레전드", short: "LoL",    shortEn: "LoL",      shortZh: "LoL",    href: "/lol/",           cal: "lol" },
    "pokemon":        { name: "포켓몬 챔피언스", short: "포켓몬",  shortEn: "Pokémon",  shortZh: "寶可夢",  href: "/pokemon/",       cal: "pokemon",     code: "pokemon" },
    "tft":            { name: "전략적 팀 전투",   short: "TFT",    shortEn: "TFT",      shortZh: "戰棋",    href: "/tft/",           cal: "tft" },
    "silver-palace":  { name: "실버 팰리스",     short: "실팰",   shortEn: "Silver",   shortZh: "白銀之城", href: "/silver-palace/", cal: "silver",      code: "silver" },
    "ananta":         { name: "무한대(ANANTA)",  short: "ANANTA", shortEn: "ANANTA",   shortZh: "無限大",  href: "/ko/ananta/",     cal: "ananta",      reg: "ananta" },
    "palworld-mobile":{ name: "팰월드 모바일",   short: "팰월드", shortEn: "Palworld", shortZh: "幻獸帕魯", href: "/ko/palworld-mobile/", reg: "palworld-mobile" },
    "wuwa":           { name: "명조",            short: "명조",   shortEn: "WuWa",     shortZh: "鳴潮",    href: "/wuwa/",          cal: "wuwa",        code: "wuwa" },
    "genshin":        { name: "원신",            short: "원신",   shortEn: "Genshin",  shortZh: "原神",    href: "/genshin/",       cal: "genshin",     code: "genshin" },
    "starrail":       { name: "붕괴: 스타레일", short: "스타레일", shortEn: "Star Rail", shortZh: "星穹鐵道", href: "/starrail/",   cal: "starrail",    code: "starrail" },
    "gta-6":          { name: "GTA 6",           short: "GTA 6",  shortEn: "GTA 6",    shortZh: "GTA 6",   href: "/ko/gta-6/",      reg: "gta-6" },
    "arc-raiders":    { name: "아크 레이더스",   short: "아크",   shortEn: "ARC",      shortZh: "ARC",     href: "/arc-raiders/" },
    "dednet":         { name: "PUBG: DED.NET",   short: "DED.NET", shortEn: "DED.NET", shortZh: "DED.NET", href: "/ko/dednet/",    reg: "dednet" },
    "maplestory":     { name: "메이플스토리",    short: "메이플", shortEn: "Maple",    shortZh: "楓之谷",  href: "/maplestory/" },
    "sts2":           { name: "슬레이더 스파이어 2", short: "슬더스2", shortEn: "StS2",  shortZh: "尖塔2",   href: "/sts2/" }
  };
  var MAX_FAVS = 12;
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
      gameEn: "WuWa", nameEn: "WuWa 4.0", gameZh: "鳴潮", nameZh: "鳴潮 4.0",
      start: "2026-12-22T05:00", end: "2026-12-22T12:00", note: "보상 별의 소리 300·결정 용제 2",
      noteEn: "Reward: Astrite 300 · Crystal Solvent 2", noteZh: "獎勵：星聲 300 · 結晶溶劑 2" },
    { id: "s-maint", slug: "starrail", g: "starrail", type: "maint", game: "스타레일", name: "스타레일 4.8",   action: "점검",
      gameEn: "Star Rail", nameEn: "Star Rail 4.8", gameZh: "星穹鐵道", nameZh: "星穹鐵道 4.8",
      start: "2026-12-23T07:00", end: "2026-12-23T12:00", note: "정확 시각 공식 미공지",
      noteEn: "Exact time not announced", noteZh: "官方未公布確切時間" },
    { id: "t-next",  slug: "tft",      g: "tft",      type: "patch", game: "TFT",      name: "TFT 다음",      action: "패치",
      gameEn: "TFT", nameEn: "Next TFT patch", gameZh: "聯盟戰棋", nameZh: "聯盟戰棋 下次更新",
      start: "2027-01-06", note: "시각 미공지", noteEn: "Time TBA", noteZh: "時間未公布" },
    { id: "l-next",  slug: "lol",      g: "lol",      type: "patch", game: "LoL",      name: "LoL 27.1",      action: "패치",
      gameEn: "LoL", nameEn: "LoL 27.1", gameZh: "LoL", nameZh: "LoL 27.1",
      start: "2027-01-07", note: "시각 미공지", noteEn: "Time TBA", noteZh: "時間未公布" }
  ];

  /* 070-E 전 화면 공통 라벨 — 홈(ko · en · zh-Hant)의 내 게임 바 · 오늘 핵심 · 하단 이동 바.
     calendar · feed · MY 는 ko 라벨을 그대로 씁니다(068-E와 같은 문구). */
  var LANG_SLUG = { ko: "ko", en: "en", "zh-Hant": "zh-hant" };
  var CODE_LABEL_EN = { silver: "Silver Palace", genshin: "Genshin", wuwa: "WuWa", starrail: "Star Rail", pokemon: "Pokémon" };
  var CODE_LABEL_ZH = { silver: "白銀之城", genshin: "原神", wuwa: "鳴潮", starrail: "星穹鐵道", pokemon: "寶可夢" };
  var LABELS = {
    ko: {
      mygames: "내 게임", edit: "편집 →", today: "오늘 핵심", allGames: "전체",
      barAria: "내 게임 바로가기",
      barEmpty: "내 게임을 고르면 여기에 빠르게 모여요.", barPick: "내 게임 고르기 →",
      actCalendar: "일정 전체", actTasks: "남은 숙제", actNews: "새 소식",
      dock: { home: "홈", calendar: "일정", feed: "피드", my: "MY", codes: "코드" }, dockAria: "빠른 이동",
      couponsTitle: "오늘 마감 쿠폰", couponsLink: "쿠폰 센터 →",
      patchesTitle: "임박 패치·점검", patchesLink: "캘린더 →", scopeAll: "전체 기준",
      countUnit: "개", timeTba: "시각 미공지", maintTag: "점검", patchTag: "패치",
      ddayLive: "진행 중", ddayToday: "오늘", ddayPrefix: "D-",
      endingNow: "곧 마감", endsToday: "오늘 마감",
      weekdays: ["일", "월", "화", "수", "목", "금", "토"], dateSuffix: "KST",
      dateLabel: function (p) { return Number(p.m) + "월 " + Number(p.d) + "일 (" + this.weekdays[p.dow] + ") " + this.dateSuffix; },
      todayLine: function (o) {
        /* 071-E 글 짧게: 다음 항목은 점검/패치 구분을 빼고 게임·버전 이름만 씁니다(명조 4.0 D-1). */
        return "오늘 마감 쿠폰 <b>" + o.coupons + "</b>개" + (o.couponScope ? " (" + esc(o.couponScope) + ")" : "") +
          " · 패치·점검 <b>" + o.patches + "</b>개" +
          (o.next ? " · 다음 <b>" + esc(o.next.name || o.next.title) + "</b> " + esc(o.next.ddayText) : "");
      }
    },
    en: {
      mygames: "My games", edit: "Edit →", today: "Today at a glance", allGames: "All",
      barAria: "My game shortcuts",
      barEmpty: "Pick your games and they will gather here.", barPick: "Choose my games →",
      actCalendar: "Calendar", actTasks: "Tasks left", actNews: "Latest news",
      dock: { home: "Home", calendar: "Calendar", feed: "Feed", my: "MY", codes: "Codes" }, dockAria: "Quick navigation",
      couponsTitle: "Ending today", couponsLink: "Code center →",
      patchesTitle: "Patch & maintenance", patchesLink: "Calendar →", scopeAll: "All games",
      countUnit: "", timeTba: "Time TBA", maintTag: "Maintenance", patchTag: "Patch",
      ddayLive: "Live", ddayToday: "Today", ddayPrefix: "D-",
      endingNow: "Ending now", endsToday: "Ends today",
      weekdays: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"], dateSuffix: "KST",
      dateLabel: function (p) { return Number(p.m) + "/" + Number(p.d) + " (" + this.weekdays[p.dow] + ") " + this.dateSuffix; },
      todayLine: function (o) {
        return "Codes ending today <b>" + o.coupons + "</b>" + (o.couponScope ? " (" + esc(o.couponScope) + ")" : "") +
          " · Patches <b>" + o.patches + "</b>" +
          (o.next ? " · Next <b>" + esc(o.next.name || o.next.title) + "</b> " + esc(o.next.ddayText) : "");
      }
    },
    "zh-Hant": {
      mygames: "我的遊戲", edit: "編輯 →", today: "今日重點", allGames: "全部",
      barAria: "我的遊戲捷徑",
      barEmpty: "選好遊戲後，這裡會快速集合。", barPick: "選擇我的遊戲 →",
      actCalendar: "行事曆", actTasks: "剩餘任務", actNews: "最新消息",
      dock: { home: "首頁", calendar: "行程", feed: "動態", my: "MY", codes: "兌換碼" }, dockAria: "快速導覽",
      couponsTitle: "今日到期兌換碼", couponsLink: "兌換碼中心 →",
      patchesTitle: "近期更新・維護", patchesLink: "行事曆 →", scopeAll: "全部遊戲",
      countUnit: "個", timeTba: "時間未公布", maintTag: "維護", patchTag: "更新",
      ddayLive: "進行中", ddayToday: "今日", ddayPrefix: "D-",
      endingNow: "即將截止", endsToday: "今日截止",
      weekdays: ["週日", "週一", "週二", "週三", "週四", "週五", "週六"], dateSuffix: "KST",
      dateLabel: function (p) { return Number(p.m) + "月" + Number(p.d) + "日（" + this.weekdays[p.dow] + "）" + this.dateSuffix; },
      todayLine: function (o) {
        return "今日到期兌換碼 <b>" + o.coupons + "</b>個" + (o.couponScope ? "（" + esc(o.couponScope) + "）" : "") +
          " · 更新・維護 <b>" + o.patches + "</b>個" +
          (o.next ? " · 下一個 <b>" + esc(o.next.name || o.next.title) + "</b> " + esc(o.next.ddayText) : "");
      }
    }
  };
  function labelsOf(lang) { return LABELS[lang] || LABELS.ko; }
  function langSlugOf(lang) { return LANG_SLUG[lang] || "ko"; }
  function shortOf(g, lang) {
    if (!g) return "";
    if (lang === "en") return g.shortEn || g.short;
    if (lang === "zh-Hant") return g.shortZh || g.short;
    return g.short;
  }
  function durationEn(ms) {
    if (ms <= 0) return "0m left";
    var total = Math.floor(ms / 60000);
    if (total < 1) return "<1m left";
    var d = Math.floor(total / 1440), h = Math.floor((total % 1440) / 60), m = total % 60;
    if (d > 0) return d + "d" + (h ? " " + h + "h" : "") + (m && d < 2 ? " " + m + "m" : "") + " left";
    if (h > 0) return h + "h" + (m ? " " + m + "m" : "") + " left";
    return m + "m left";
  }
  function durationZh(ms) {
    if (ms <= 0) return "即將截止";
    var total = Math.floor(ms / 60000);
    if (total < 1) return "不到 1 分鐘";
    var d = Math.floor(total / 1440), h = Math.floor((total % 1440) / 60), m = total % 60;
    if (d > 0) return d + "天" + (h ? h + "小時" : "") + (m && d < 2 ? m + "分" : "") + " 剩餘";
    if (h > 0) return h + "小時" + (m ? m + "分" : "") + " 剩餘";
    return m + "分 剩餘";
  }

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
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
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
    var nowMs = now.getTime();
    var today = kstParts(nowMs);
    var todayKey = today.y + "-" + today.m + "-" + today.d;
    /* scoped=true: 즐겨찾기 게임만 · scoped=false: 전체 게임 */
    function collect(scoped) {
      var out = [];
      for (var i = 0; i < api.active.length; i++) {
        var c = api.active[i];
        if (!c || !c.g || !c.code) continue;
        if (scoped && !favSet[c.g]) continue;
        if (used[c.g + ":" + c.code]) continue;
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
          var sameDay = (p.y + "-" + p.m + "-" + p.d) === todayKey;
          if (lang === "en") {
            left = hours <= 0 ? L.endingNow : durationEn(exact.getTime() - nowMs);
            when = (sameDay ? "Ends today " : "Ends " + p.m + "-" + p.d + " ") + hm;
          } else if (lang === "zh-Hant") {
            left = hours <= 0 ? L.endingNow : durationZh(exact.getTime() - nowMs);
            when = (sameDay ? "今日 " : p.m + "-" + p.d + " ") + hm + " 截止";
          } else {
            left = hours <= 0 ? "곧 마감" : (typeof api.durationKo === "function" ? api.durationKo(exact.getTime() - nowMs) + " 남음" : "오늘 마감");
            when = (sameDay ? "오늘 " : (p.m + "-" + p.d + " ")) + hm + " 마감";
          }
        } else {
          left = lang === "ko" ? "오늘 마감" : L.endsToday;
          when = lang === "ko" ? "시각 미공지" : L.timeTba;
        }
        var sortAt = typeof api.sortTime === "function" ? api.sortTime(c, now) : Infinity;
        out.push({
          code: c, info: info, status: status, id: c.g + ":" + c.code,
          slug: CODE_TO_SLUG[c.g] || "", sortAt: sortAt,
          left: left, when: when, exact: exact ? exact.getTime() : null,
          rewardShort: shortReward(c.reward)
        });
      }
      return out;
    }
    var out, scopeAll = false;
    if (options.fallbackAll) {
      /* 홈(#115 빠른 칩)과 같은 범위 규칙: 내 게임에 해당 쿠폰이 있으면 내 게임만,
         없으면(또는 즐겨찾기가 비었으면) 전체 기준으로 전환하고 scopeAll 로 알립니다. */
      out = favs.length ? collect(true) : [];
      if (!out.length) { out = collect(false); scopeAll = true; }
    } else {
      out = collect(true);
    }
    for (var k = 0; k < out.length; k++) out[k].scopeAll = scopeAll;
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
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
    var lb = options.labels || {};
    var title = lb.title || L.couponsTitle;
    var link = lb.link || L.couponsLink;
    var unit = lb.unit === undefined ? L.countUnit : lb.unit;
    var labelMap = lang === "en" ? CODE_LABEL_EN : (lang === "zh-Hant" ? CODE_LABEL_ZH : CODE_LABEL);
    var rows = "";
    for (var i = 0; i < items.length; i++) {
      var it = items[i], c = it.code;
      rows += '<li><a class="of-coupon" href="' + esc(couponHref(c, base)) + '" data-of-coupon="' + esc(it.id || (c.g + ":" + c.code)) + '" data-code-game="' + esc(c.g) + '">' +
        '<span class="of-coupon-top">' +
          '<span class="of-tag" data-g="' + esc(c.g) + '">' + esc(labelMap[c.g] || c.label || c.g) + '</span>' +
          '<span class="of-left">' + esc(it.left) + '</span>' +
          '<span class="of-arrow" aria-hidden="true">→</span>' +
        '</span>' +
        '<b class="of-code mono">' + esc(c.code) + '</b>' +
        '<span class="of-when">' + esc(it.when) + (it.rewardShort ? ' · ' + esc(it.rewardShort) : '') + '</span>' +
      '</a></li>';
    }
    var scopeNote = options.scopeLabel ? ' ' + esc(options.scopeLabel) : '';
    var linkHref = base + "/codes/" + (options.linkHash || "");
    return '<div class="of-sub-head"><h3>' + esc(title) + '</h3><span class="of-count">' + items.length + esc(unit) + scopeNote + '</span>' +
      '<a class="of-sub-link" href="' + esc(linkHref) + '">' + esc(link) + '</a></div>' +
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
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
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
      var itemName = lang === "en" ? (it.nameEn || it.name) : (lang === "zh-Hant" ? (it.nameZh || it.name) : it.name);
      var itemGame = lang === "en" ? (it.gameEn || it.game) : (lang === "zh-Hant" ? (it.gameZh || it.game) : it.game);
      var itemNote = lang === "en" ? (it.noteEn !== undefined ? it.noteEn : it.note)
        : (lang === "zh-Hant" ? (it.noteZh !== undefined ? it.noteZh : it.note) : it.note);
      var actionTag = lang === "ko" ? (it.action || (it.type === "maint" ? "점검" : "패치"))
        : (it.type === "maint" ? L.maintTag : L.patchTag);
      var when;
      if (String(it.start).indexOf("T") === -1) {
        when = sp.m + "-" + sp.d + "(" + L.weekdays[sp.dow] + ") " + (itemNote || L.timeTba);
      } else {
        when = sp.m + "-" + sp.d + "(" + L.weekdays[sp.dow] + ") " + hm;
        if (it.end && String(it.end).indexOf("T") > -1) {
          var ep = kstParts(parseKst(it.end).getTime());
          when += "~" + ep.h + ":" + ep.mi;
        }
        if (itemNote) when += " · " + itemNote;
      }
      var g = GAMES[it.slug] || { href: "/", short: it.game, name: it.game };
      candidates.push({
        id: it.id, slug: it.slug, g: it.g, type: it.type, game: itemGame,
        name: itemName || it.title, title: (itemName || it.title) + " " + actionTag,
        start: it.start, startMs: startMs, endMs: endMs, running: running, dday: dd,
        favMatch: favMatch, when: when, href: base + (g.href || "/"),
        ddayText: running ? L.ddayLive : (dd === 0 ? L.ddayToday : L.ddayPrefix + dd),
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
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
    var lb = options.labels || {};
    var title = lb.title || L.patchesTitle;
    var link = lb.link || L.patchesLink;
    var unit = lb.unit === undefined ? L.countUnit : lb.unit;
    var rows = "";
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var tag = lang === "ko" ? (it.type === "maint" ? "점검" : "패치") : (it.type === "maint" ? L.maintTag : L.patchTag);
      rows += '<li><a class="of-patch" href="' + esc(it.href) + '" data-of-patch="' + esc(it.id) + '">' +
        '<span class="of-dday" data-u="' + esc(it.urgency || "") + '">' + esc(it.ddayText) + '</span>' +
        '<span class="of-patch-main">' +
          '<span class="of-patch-top">' +
            '<span class="of-ptag" data-t="' + esc(it.type) + '">' + esc(tag) + '</span>' +
            '<b class="of-patch-title">' + esc(it.name || it.title) + '</b>' +
          '</span>' +
          '<span class="of-patch-when">' + esc(it.when) + '</span>' +
        '</span>' +
        '<span class="of-arrow" aria-hidden="true">→</span>' +
      '</a></li>';
    }
    var scopeNote = options.scopeLabel ? ' ' + esc(options.scopeLabel) : '';
    return '<div class="of-sub-head"><h3>' + esc(title) + '</h3><span class="of-count">' + items.length + esc(unit) + scopeNote + '</span>' +
      '<a class="of-sub-link" href="' + esc(base + "/calendar/") + '">' + esc(link) + '</a></div>' +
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
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
    var ls = langSlugOf(lang);
    var items = [
      { id: "home", label: L.dock.home, href: base + "/" + ls + "/" },
      { id: "calendar", label: L.dock.calendar, href: base + "/calendar/" },
      { id: "feed", label: L.dock.feed, href: base + "/feed/" },
      { id: "my", label: L.dock.my, href: base + "/my/" },
      { id: "codes", label: L.dock.codes, href: base + "/codes/" }
    ];
    var html = "";
    for (var i = 0; i < items.length; i++) {
      var it = items[i];
      var cur = it.id === "home" ? (page === "home" || page === "hub") : (page === it.id);
      /* 073-E: 활성 탭은 aria-current 와 is-active 클래스를 함께 씁니다(전 화면 동일 규격). */
      html += '<a href="' + esc(it.href) + '"' + (cur ? ' aria-current="page" class="is-active"' : '') +
        ' data-of-dock="' + esc(it.id) + '">' +
        DOCK_ICONS[it.id] + '<span>' + esc(it.label) + '</span></a>';
    }
    return html;
  }

  /* ---------- 070-E 전 화면 공통: 내 게임 바로가기 바 · 오늘 핵심 ---------- */
  function hubHref(slug, base, lang) {
    var g = GAMES[slug];
    if (!g) return trimBase(base) + "/";
    if (g.reg) return trimBase(base) + "/" + langSlugOf(lang) + "/" + g.reg + "/";
    return trimBase(base) + (g.href || "/");
  }
  /* 홈 · 코드 · 게임 허브에서는 필터 버튼 대신 각 게임 허브로 바로 가는 링크 칩입니다. */
  function hubBarHtml(opts) {
    var options = opts || {};
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
    var base = trimBase(options.base || "");
    var favs = options.favSlugs || readFavSlugs();
    var active = options.active || "";
    if (!favs.length) {
      return '<p class="of-empty">' + esc(L.barEmpty) + '</p>' +
        '<a class="of-bigbtn" href="' + esc(base + "/my/") + '">' + esc(L.barPick) + '</a>';
    }
    var html = '<a class="of-gbtn of-gbtn--link" href="' + esc(base + "/" + langSlugOf(lang) + "/#games") + '" data-of-hub="all">' + esc(L.allGames) + '</a>';
    for (var i = 0; i < favs.length; i++) {
      var slug = favs[i];
      var g = GAMES[slug];
      if (!g) continue;
      var cur = slug === active;
      html += '<a class="of-gbtn of-gbtn--link" href="' + esc(hubHref(slug, base, lang)) + '" data-of-hub="' + esc(slug) + '"' +
        (cur ? ' aria-current="page"' : '') + ' title="' + esc(lang === "ko" ? g.name : shortOf(g, lang)) + '">' + esc(shortOf(g, lang)) + '</a>';
    }
    return html;
  }
  function universalMountHtml(opts) {
    var options = opts || {};
    var lang = options.lang || "ko";
    var L = labelsOf(lang);
    var base = trimBase(options.base || "");
    var now = options.now || new Date();
    var active = options.active || "";
    var favs = options.favSlugs || readFavSlugs();
    var coupons = todayCoupons(now, { favSlugs: favs, lang: lang, fallbackAll: true });
    var patches = urgentPatches(now, { favSlugs: favs, lang: lang });
    var nextPatch = patches.length ? patches[0] : null;
    var dateText = L.dateLabel(kstParts(now.getTime()));
    var couponScopeAll = !!(coupons.length && coupons[0].scopeAll);
    var couponScope = couponScopeAll ? L.scopeAll : "";
    var lineHtml = L.todayLine({ coupons: coupons.length, patches: patches.length, next: nextPatch, couponScope: couponScope });
    var cpHtml = couponsHtml(coupons, {
      base: base, lang: lang, scopeLabel: couponScope,
      linkHash: coupons.length ? (couponScopeAll ? "#today-all" : "#today-favs") : ""
    });
    var scopeLabel = (patches.length && patches[0].scopeAll && favs.length) ? L.scopeAll : "";
    var ptHtml = patchesHtml(patches, { base: base, lang: lang, scopeLabel: scopeLabel });
    return '<section class="of-card of-mygames" aria-labelledby="of-mygames-title">' +
        '<div class="of-head">' +
          '<h2 id="of-mygames-title">' + esc(L.mygames) + '</h2>' +
          '<span class="of-count" id="of-fav-count">' + favs.length + ' / ' + MAX_FAVS + '</span>' +
          '<a class="of-link" href="' + esc(base + "/my/") + '">' + esc(L.edit) + '</a>' +
        '</div>' +
        '<div class="of-games" id="of-fav-row" role="group" aria-label="' + esc(L.barAria) + '">' +
          hubBarHtml({ favSlugs: favs, active: active, base: base, lang: lang }) +
        '</div>' +
      '</section>' +
      '<section class="of-card of-today" aria-labelledby="of-today-title">' +
        '<div class="of-head">' +
          '<h2 id="of-today-title">' + esc(L.today) + '</h2>' +
          '<span class="of-date" id="of-today-date">' + esc(dateText) + '</span>' +
        '</div>' +
        '<p class="of-today-line" id="of-today-line">' + lineHtml + '</p>' +
        '<div class="of-actions" id="of-actions">' +
          '<a class="of-btn" href="' + esc(base + "/calendar/") + '">' + esc(L.actCalendar) + '</a>' +
          '<a class="of-btn" href="' + esc(base + "/my/#tab-tasks") + '">' + esc(L.actTasks) + '</a>' +
          '<a class="of-btn" href="' + esc(base + "/feed/") + '">' + esc(L.actNews) + '</a>' +
        '</div>' +
        '<div class="of-sub" id="of-coupons"' + (cpHtml ? '' : ' hidden') + '>' + cpHtml + '</div>' +
        '<div class="of-sub" id="of-patches"' + (ptHtml ? '' : ' hidden') + '>' + ptHtml + '</div>' +
      '</section>';
  }
  /* 페이지가 --panel/--panel-2/--panel-3 · --rose · --amber 같은 공용 토큰을 빠뜨린 독립 허브도
     같은 카드 색·대비가 나오도록 모자란 토큰만 이 요소 안쪽에만 보충합니다. */
  function applyTokens(el) {
    if (!el || !el.style || typeof getComputedStyle !== "function" || typeof document === "undefined") return;
    var rootEl = document.documentElement;
    var cs = getComputedStyle(rootEl);
    var dark = (rootEl.getAttribute && rootEl.getAttribute("data-theme")) === "dark";
    var get = function (name) { return cs.getPropertyValue ? String(cs.getPropertyValue(name) || "").trim() : ""; };
    var mono = 'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace';
    var rules = [
      ["--panel", ["--panel", "--surface"], dark ? "#111722" : "#ffffff"],
      ["--panel-2", ["--panel-2", "--surface-2", "--panel", "--surface"], dark ? "#171e2e" : "#f4f6f9"],
      ["--panel-3", ["--panel-3", "--surface-3", "--panel-2", "--surface-2"], dark ? "#1e263a" : "#e8ecf2"],
      ["--text-2", ["--text-2", "--muted"], dark ? "#b0b9cc" : "#46596a"],
      ["--text-3", ["--text-3", "--muted-2"], dark ? "#8a95ad" : "#5f6b7e"],
      ["--line", ["--line", "--border"], dark ? "rgba(255,255,255,.12)" : "rgba(15,23,42,.12)"],
      ["--line-2", ["--line-2", "--border-strong"], dark ? "rgba(255,255,255,.22)" : "rgba(15,23,42,.24)"],
      ["--gold", ["--gold", "--accent"], dark ? "#ffd166" : "#c9184a"],
      ["--gold-2", ["--gold-2"], dark ? "#ffd166" : "#b01843"],
      ["--gold-soft", ["--gold-soft", "--accent-soft"], dark ? "rgba(255,209,102,.14)" : "rgba(201,24,74,.09)"],
      ["--rose", ["--rose"], dark ? "#f0798f" : "#b42343"],
      ["--amber", ["--amber"], dark ? "#eab65a" : "#8a5a00"],
      ["--mono", ["--mono"], mono]
    ];
    for (var i = 0; i < rules.length; i++) {
      var target = rules[i][0], alts = rules[i][1], fallback = rules[i][2];
      var force = (target === "--rose" || target === "--amber");
      if (!force && get(target)) continue;
      var val = "";
      if (!force) {
        for (var j = 0; j < alts.length; j++) { var v = get(alts[j]); if (v) { val = v; break; } }
      }
      try { el.style.setProperty(target, val || fallback); } catch (e) {}
    }
  }
  function isLeadingBanner(el) {
    if (!el || !el.tagName || String(el.tagName).toUpperCase() !== "SECTION") return false;
    var cls = " " + String(el.className || "").replace(/\s+/g, " ") + " ";
    return cls.indexOf(" hero") !== -1 || cls.indexOf(" nx-strip") !== -1 || cls.indexOf("banner") !== -1;
  }
  /* 홈의 히어로 · 게임 지면의 상단 배너 아래로 내려, 카드가 첫 본문이 되게 합니다. */
  function moveAfterLeadingHero(node) {
    if (!node || !node.parentNode || !node.nextElementSibling) return;
    var sib = node.nextElementSibling;
    while (sib && isLeadingBanner(sib)) {
      var after = sib.nextElementSibling;
      node.parentNode.insertBefore(node, after);
      sib = after;
    }
  }
  var universalBooted = false;
  function bootUniversal() {
    if (universalBooted || typeof document === "undefined" || !document.querySelector) return;
    universalBooted = true;
    var docEl = document.documentElement || {};
    var body = document.body || {};
    var node = document.querySelector("[data-of-universal]");
    var base = (node && node.getAttribute("data-base")) || (docEl.getAttribute && docEl.getAttribute("data-of-base")) || "";
    var bodyLang = (body.getAttribute && body.getAttribute("data-lang")) || "ko";
    var bodyPage = (body.getAttribute && body.getAttribute("data-page")) || "";
    var lang = (node && node.getAttribute("data-lang")) || bodyLang;
    if (!LABELS[lang]) lang = "ko";
    var page = (node && node.getAttribute("data-page")) || bodyPage;
    var active = (node && node.getAttribute("data-game")) || "";

    var dock = document.getElementById ? document.getElementById("of-dock") : null;
    if (!dock && document.createElement && document.body) {
      dock = document.createElement("nav");
      dock.className = "of-dock";
      dock.id = "of-dock";
      if (dock.setAttribute) dock.setAttribute("aria-label", labelsOf(lang).dockAria);
      dock.innerHTML = dockHtml({ base: base, page: page, lang: lang });
      document.body.appendChild(dock);
    }
    if (dock) applyTokens(dock);
    if (!node) return;

    moveAfterLeadingHero(node);
    applyTokens(node);
    /* 다크/라이트 전환은 페이지를 다시 열지 않으므로 토큰을 다시 맞춥니다. */
    try {
      if (root.MutationObserver && docEl && docEl.nodeType) {
        new root.MutationObserver(function (recs) {
          for (var r = 0; r < recs.length; r++) {
            if (recs[r].attributeName === "data-theme") { applyTokens(dock); applyTokens(node); break; }
          }
        }).observe(docEl, { attributes: true, attributeFilter: ["data-theme"] });
      }
    } catch (e) {}
    /* 홈 장르 탭의 초기 자동 스크롤(#games) 때문에 첫 화면이 본문 중간에서 시작하지 않도록,
       주소에 해시가 없을 때만 맨 위로 맞춥니다. (해시로 들어온 목적지는 그대로 둡니다) */
    if (page === "hub" && root.location && !root.location.hash && root.scrollTo) {
      try { root.scrollTo(0, 0); } catch (e) {}
    }

    var timer = null;
    function nextBoundary(nowMs, favs) {
      var next = (Math.floor(nowMs / 60000) + 1) * 60000;   /* 다음 분 정각 */
      var midnight = (Math.floor((nowMs + KST_OFFSET_MS) / DAY_MS) + 1) * DAY_MS - KST_OFFSET_MS;
      if (midnight > nowMs && midnight < next) next = midnight;
      var cp = todayCoupons(new Date(nowMs), { favSlugs: favs });
      for (var i = 0; i < cp.length; i++) if (cp[i].exact && cp[i].exact > nowMs && cp[i].exact < next) next = cp[i].exact;
      var pt = urgentPatches(new Date(nowMs), { favSlugs: favs });
      for (var j = 0; j < pt.length; j++) if (pt[j].startMs > nowMs && pt[j].startMs < next) next = pt[j].startMs;
      return next;
    }
    function arm(now) {
      if (timer && root.clearTimeout) root.clearTimeout(timer);
      var delay = nextBoundary(now.getTime(), readFavSlugs()) - now.getTime() + 20;
      if (delay < 250) delay = 250;
      timer = root.setTimeout(render, delay);
    }
    function render() {
      if (!node.isConnected && node.isConnected !== undefined) return;
      var now = new Date();
      var html = universalMountHtml({ base: base, lang: lang, active: active, now: now, favSlugs: readFavSlugs() });
      if (node.innerHTML !== html) node.innerHTML = html;
      arm(now);
    }
    subscribe(render);
    render();
  }
  if (typeof document !== "undefined" && document.addEventListener) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", bootUniversal);
    else bootUniversal();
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
    labels: LABELS,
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
    hubBarHtml: hubBarHtml,
    scopeHtml: scopeHtml,
    dockHtml: dockHtml,
    universalMountHtml: universalMountHtml,
    bootUniversal: bootUniversal,
    subscribe: subscribe,
    notify: notify
  };
  if (typeof module !== "undefined" && module.exports) module.exports = root.NEXA_ONEFLOW;
})(typeof window !== "undefined" ? window : this);
