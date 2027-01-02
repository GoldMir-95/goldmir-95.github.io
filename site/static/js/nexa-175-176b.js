/* NEXA 175~176-B — 통합 검색·알림 설정·검증 결과 표시 UI (의존성 없음)
   175-B/177-B: 기존 search.js(초성·오타 보정 포함) 위에 게임 필터와 출처 상태를 얹는다.
     · 175-A 계약 엔드포인트가 기본값이다: GET /api/search/unified?q=&game=&lang=&limit=
       meta[name="nexa-search-api"]·window.NEXA_SEARCH_API 로 덮어쓸 수 있고,
       빈 문자열이면 API를 끄고 로컬 색인만 쓴다. 실패·시간초과·형식 오류면
       로컬 색인으로 폴백한다(게임 필터 시 배지로 명시, 필터 없으면 기존
       search.js 로컬 결과가 이미 보이므로 중복 박스를 띄우지 않는다).
       한 번 실패하면 이 페이지에서는 재시도하지 않는다(정적 배포 404 반복 방지).
     · 알림 설정은 비PII 토글만 nexa:175-notify:v1 에 저장하고, 같은 불리언만
       GET/PUT /api/alerts/preferences 로 동기화한다. 이름·메일·기기 정보 없음.
       동기화 실패 시 로컬 저장만으로 폴백하고 그 상태를 화면에 명시한다.
   176-B: ANANTA 출시 검증·가챠 계산기 수학 불변식 결과를 표시한다.
     · A 검증기 출력(window.NEXA_176_VALIDATION)이 있으면 그대로(정제해서) 보여주고,
       없으면 이 페이지 DOM에서 확인되는 사실만 점검한다(없는 날짜·수치 날조 금지).
     · 가챠 확률은 사용자가 직접 입력한 값으로만 계산한다. 게임별 기본값 날조 없음. */
(function () {
  "use strict";

  var NOTIFY_KEY = "nexa:175-notify:v1";
  var TOPICS = ["codes", "schedule", "patch", "favs"];
  /* 175-A API 계약(177-B 연동 점검에서 고정). */
  var SEARCH_API_PATH = "/api/search/unified";
  var ALERTS_API_PATH = "/api/alerts/preferences";
  var CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ",
             "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];

  var STRINGS = {
    ko: {
      gameAll: "모든 게임", gameFilter: "게임 필터",
      srcLocal: "NEXA 안에서 찾았어요", srcApi: "NEXA 안에서 찾았어요",
      srcFallback: "연결이 불안정해 NEXA 안에서 찾은 결과예요",
      noResults: "이 게임 안에서는 찾지 못했어요. 다른 단어나 초성(예: ㅇㅅ)으로 찾아보세요.", clearFilter: "모든 게임에서 다시 찾기",
      notifyTitle: "알림 설정",
      notifySub: "켜짐/꺼짐만 저장해요. 이름·메일 같은 개인정보는 저장하거나 보내지 않아요.",
      syncLocal: "이 브라우저에만 저장돼요", syncServer: "서버에도 저장됐어요 (개인정보 없음)", syncing: "저장 상태 확인 중…",
      master: "알림 받기", permAsk: "브라우저 알림 권한 요청",
      permGranted: "브라우저 권한: 허용됨", permDenied: "브라우저 권한: 차단됨 (브라우저 설정에서 바꿀 수 있어요)",
      permDefault: "브라우저 권한: 아직 묻지 않음", permNone: "이 브라우저는 알림 권한을 지원하지 않습니다.",
      topics: { codes: "리딤 코드 만료 임박", schedule: "게임 일정", patch: "패치·업데이트", favs: "관심 게임 소식" },
      valTitle: "출시 정보 확인", gachaTitle: "가챠 확률 확인",
      valSubFallback: "이 페이지에 적힌 내용만 확인했어요. 공식 공지를 대신하지는 않아요.",
      gachaSub: "직접 입력한 값으로만 계산합니다. 매회 확률이 일정하고 서로 독립이라는 가정이며, 소프트 천장·픽업 확률 같은 게임별 규칙은 반영되지 않습니다. 게임별 확률·천장은 공식 공지를 확인해 입력하세요.",
      typeBadges: {
        champion: "LoL 챔피언", duo: "LoL 듀오", deck: "TFT 메타 덱",
        item: "TFT 아이템", mission: "실버 팰리스 임무",
        character: "실버 팰리스 캐릭터", coupon: "쿠폰", tool: "도구",
        arc: "ARC 레이더스", maple: "메이플스토리"
      },
      rate: "1회 확률(%)", pity: "천장(회)", pulls: "뽑을 횟수", guaranteed: "천장에서 확정 획득",
      prob: "최소 1회 획득 확률", pass: "통과", warn: "주의", fail: "실패", pending: "미확인",
      checks: {
        official: "공식 출처 링크가 있다", unannounced: "출시일 또는 미공지 표기가 있다",
        rateRange: "확률이 0% 초과 100% 이하다", pityInt: "천장이 1 이상의 정수다",
        pullsInt: "뽑을 횟수가 0 이상의 정수다", probRange: "계산 확률이 0~100% 범위다",
        pityGuarantee: "천장 도달 시 100% (확정 획득 입력 기준)"
      }
    },
    en: {
      gameAll: "All games", gameFilter: "Game filter",
      srcLocal: "Found within NEXA", srcApi: "Found within NEXA",
      srcFallback: "Connection unstable — showing results found within NEXA",
      noResults: "Nothing found in this game. Try another word or initial consonants (e.g. ㅇㅅ).", clearFilter: "Search all games instead",
      notifyTitle: "Notification settings",
      notifySub: "Only on/off settings are stored and synced. No personal data is stored or sent.",
      syncLocal: "Sync: saved in this browser only", syncServer: "Sync: saved on the server (no personal data)", syncing: "Sync: checking the server…",
      master: "Enable notifications", permAsk: "Request browser permission",
      permGranted: "Browser permission: granted", permDenied: "Browser permission: blocked (change it in browser settings)",
      permDefault: "Browser permission: not asked yet", permNone: "This browser does not support notifications.",
      topics: { codes: "Redeem codes expiring soon", schedule: "Game schedule", patch: "Patches & updates", favs: "Favourite game news" },
      valTitle: "Release info check", gachaTitle: "Gacha probability check",
      valSubFallback: "No automated verification result is connected yet, so this only checks what this page itself states. It does not replace official confirmation.",
      gachaSub: "Calculated only from values you enter, assuming a constant, independent rate per pull. Game-specific rules such as soft pity or featured rates are not reflected. Check official notices for each game's rates and pity.",
      typeBadges: {
        champion: "LoL champion", duo: "LoL duo", deck: "TFT meta deck",
        item: "TFT item", mission: "Silver Palace mission",
        character: "Silver Palace character", coupon: "Coupon", tool: "Tool",
        arc: "ARC Raiders", maple: "MapleStory"
      },
      rate: "Rate per pull (%)", pity: "Pity (pulls)", pulls: "Pulls", guaranteed: "Guaranteed at pity",
      prob: "Chance of at least one", pass: "Pass", warn: "Check", fail: "Fail", pending: "Not checked",
      checks: {
        official: "Official source link present", unannounced: "Release date or unannounced marking present",
        rateRange: "Rate is above 0% and at most 100%", pityInt: "Pity is an integer of 1 or more",
        pullsInt: "Pulls is an integer of 0 or more", probRange: "Computed chance is within 0–100%",
        pityGuarantee: "100% at pity (per your guaranteed input)"
      }
    },
    zh: {
      gameAll: "所有遊戲", gameFilter: "遊戲篩選",
      srcLocal: "已在 NEXA 內找到", srcApi: "已在 NEXA 內找到",
      srcFallback: "連線不穩定 — 顯示在 NEXA 內找到的結果",
      noResults: "此遊戲內找不到。換個詞或用韓文初聲搜尋（例：ㅇㅅ）試試。", clearFilter: "改為搜尋所有遊戲",
      notifyTitle: "通知設定",
      notifySub: "只儲存與同步開關設定，不保存或傳送個人資料。",
      syncLocal: "同步狀態：只儲存在這個瀏覽器", syncServer: "同步狀態：已儲存到伺服器（無個人資料）", syncing: "同步狀態：正在確認伺服器…",
      master: "接收通知", permAsk: "請求瀏覽器通知權限",
      permGranted: "瀏覽器權限：已允許", permDenied: "瀏覽器權限：已封鎖（可在瀏覽器設定更改）",
      permDefault: "瀏覽器權限：尚未詢問", permNone: "此瀏覽器不支援通知。",
      topics: { codes: "兌換碼即將到期", schedule: "遊戲行程", patch: "更新與維護", favs: "關注遊戲消息" },
      valTitle: "上市資訊驗證", gachaTitle: "抽卡機率驗證",
      valSubFallback: "自動驗證結果尚未連接，因此只檢查本頁標示的內容，不能取代官方確認。",
      gachaSub: "只用你輸入的數值計算，並假設每抽機率固定且互相獨立；軟保底、UP 機率等各遊戲規則未納入。各遊戲機率與保底請查官方公告後輸入。",
      typeBadges: {
        champion: "LoL 英雄", duo: "LoL 雙人", deck: "TFT 陣容",
        item: "TFT 裝備", mission: "白銀之城任務",
        character: "白銀之城角色", coupon: "優惠券", tool: "工具",
        arc: "ARC Raiders", maple: "新楓之谷"
      },
      rate: "單抽機率(%)", pity: "保底(抽)", pulls: "抽數", guaranteed: "保底必得",
      prob: "至少獲得一次的機率", pass: "通過", warn: "注意", fail: "失敗", pending: "未確認",
      checks: {
        official: "有官方來源連結", unannounced: "有上市日或未公布標示",
        rateRange: "機率大於 0% 且不超過 100%", pityInt: "保底為 1 以上的整數",
        pullsInt: "抽數為 0 以上的整數", probRange: "計算機率在 0~100% 範圍",
        pityGuarantee: "達保底時 100%（依你輸入的必得設定）"
      }
    }
  };

  function pickLang(raw) {
    var v = String(raw || "").toLowerCase();
    if (v.indexOf("zh") === 0) return "zh";
    if (v.indexOf("en") === 0) return "en";
    return "ko";
  }

  function initials(text) {
    var out = "", value = String(text == null ? "" : text);
    for (var i = 0; i < value.length; i += 1) {
      var ch = value.charAt(i), code = ch.charCodeAt(0);
      if (/\s/.test(ch)) continue;
      out += (code >= 0xac00 && code <= 0xd7a3) ? CHO[Math.floor((code - 0xac00) / 588)] : ch;
    }
    return out;
  }

  function escapeHtml(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  /* 색인 항목에는 게임 슬러그 필드가 없어 URL 첫 구간에서 슬러그를 얻는다.
     API의 game 파라미터는 이 슬러그를 쓰고, 로컬 필터는 슬러그·제목 접두
     ("게임 · 도구")·키워드 중 하나로 가른다. */
  function entrySlug(entry) {
    if (!entry) return "";
    if (typeof entry.slug === "string" && entry.slug) return entry.slug;
    var parts = String(entry.url || entry.href || "").split(/[?#]/)[0]
      .split("/").filter(function (x) { return x; });
    if (parts.length && ["ko", "en", "zh", "zh-hant"].indexOf(parts[0].toLowerCase()) !== -1) parts.shift();
    /* 게임 허브·하위 페이지 모두 언어 다음 첫 구간이 게임 슬러그다(/ko/genshin/calc/). */
    return parts.length ? parts[0] : "";
  }
  function entryInGame(entry, game) {
    if (!game) return true;
    if (!entry) return false;
    if (entry.game === game) return true; /* 219-B: 통합검색 arc 등 game 필드 직접 매칭 */
    if (entrySlug(entry) === game) return true;
    var title = String(entry.title || "");
    if (title === game || title.indexOf(game + " · ") === 0) return true;
    return String(entry.keys || "").split(/\s+/).indexOf(game) !== -1;
  }
  function filterByGame(entries, game) {
    return (Array.isArray(entries) ? entries : []).filter(function (e) { return entryInGame(e, game); });
  }
  function gameTitles(entries) {
    var seen = {}, out = [];
    (Array.isArray(entries) ? entries : []).forEach(function (e) {
      if (e && e.kind === "game" && e.title && !seen[e.title]) { seen[e.title] = true; out.push(e.title); }
    });
    return out.sort();
  }
  /* 필터 옵션: value=API game 슬러그(없으면 제목), label=제목. */
  function gameOptions(entries) {
    var seen = {}, out = [];
    (Array.isArray(entries) ? entries : []).forEach(function (e) {
      if (!e || e.kind !== "game" || !e.title) return;
      var value = entrySlug(e) || e.title;
      if (seen[value]) return;
      seen[value] = true;
      out.push({ value: value, label: e.title });
    });
    return out.sort(function (a, b) { return a.label < b.label ? -1 : a.label > b.label ? 1 : 0; });
  }

  /* API 응답 정제: 제목·안전한 내부 경로만 통과. 외부/스크립트 URL은 버린다.
     175-A 응답은 기존 SearchHit 규약(results[].title/subtitle/href)을 따를 수 있어
     url/sub 표기와 함께 모두 받는다. ok:false 오류 응답은 결과로 치지 않는다. */
  function safeUrl(url) {
    var u = String(url || "").trim();
    if (!u || u.indexOf("//") === 0 || u.indexOf("\\") !== -1) return "";
    if (/^[a-z][a-z0-9+.-]*:/i.test(u)) return "";
    return u;
  }
  function apiResultRows(payload) {
    if (Array.isArray(payload)) return payload;
    if (!payload || typeof payload !== "object" || payload.ok === false) return null;
    if (Array.isArray(payload.results)) return payload.results;
    if (Array.isArray(payload.items)) return payload.items;
    if (Array.isArray(payload.data)) return payload.data;
    return null;
  }
  function sanitizeApiResults(payload, lang) {
    /* 263-B: 배지는 표시 언어(STRINGS.typeBadges)로. lang 생략 시 문서 언어, 없으면 ko(기존 동작). */
    var badges = STRINGS[pickLang(lang ||
      (typeof document !== "undefined" && document.body &&
       document.body.getAttribute && document.body.getAttribute("data-lang")) ||
      (typeof document !== "undefined" && document.documentElement &&
       document.documentElement.lang) || "ko")].typeBadges;
    var rows = apiResultRows(payload) || [];
    var out = [];
    rows.slice(0, 24).forEach(function (r) {
      if (!r || typeof r !== "object") return;
      var title = typeof r.title === "string" ? r.title : (typeof r.name === "string" ? r.name : "");
      if (!title.trim()) return;
      var url = safeUrl(r.url || r.href || r.path);
      if (!url) return;
      var sub = [r.sub, r.subtitle, r.description].filter(function (x) {
        return typeof x === "string" && x.trim();
      })[0] || "";
      /* 219-B: arc 타입 등 game/type/badge를 버리지 않는다(빈 배지 방지).
         235-B: API hit에는 badge 필드가 없어(nextjs-app unified-search
         UnifiedSearchHit = id/game/type/title/subtitle/href…) 이 폴백이
         유일한 배지 공급원이다. arc만 처리해 232-A에서 신설된 maple 행과
         champion/duo/deck/item/mission/character/coupon/tool 행까지 전부
         빈 배지였다. 서버 UNIFIED_TYPE_LABELS를 그대로 미러링한다
         (r.type === "arc" → "ARC 레이더스", r.type === "maple" → "메이플스토리").
         263-B: 그 한국어 10종은 STRINGS[lang].typeBadges로 옮겨 언어별 분기(ko 동일). */
      var badge = typeof r.badge === "string" && r.badge.trim() ? r.badge.trim()
        : (badges[r.type] ||
           (r.game === "arc-raiders" ? badges.arc
            : r.game === "maplestory" ? badges.maple : ""));
      out.push({ title: title.trim().slice(0, 200), url: url, sub: sub.trim().slice(0, 300),
                 game: typeof r.game === "string" ? r.game : "",
                 type: typeof r.type === "string" ? r.type : "", badge: badge });
    });
    return out;
  }
  /* 응답 형식이 계약과 어긋나면(행 배열 없음·ok:false·행은 있는데 전부 탈락)
     빈 API 결과로 보여주지 않고 로컬 폴백 대상으로 판정한다. */
  function isUsableApiPayload(payload) {
    var rows = apiResultRows(payload);
    if (!rows) return false;
    return rows.length === 0 || sanitizeApiResults(payload).length > 0;
  }
  /* 주소 결정: window 값 > meta 값 > 계약 기본 경로. 빈 문자열은 명시적 끄기. */
  function apiUrlFrom(windowValue, metaValue, defaultPath) {
    if (typeof windowValue === "string") return windowValue;
    if (typeof metaValue === "string") return metaValue;
    return defaultPath;
  }
  function apiLang(lang) { return lang === "zh" ? "zh-Hant" : (lang || "ko"); }
  function buildSearchUrl(base, q, game, lang) {
    var url = String(base || "") + (String(base || "").indexOf("?") === -1 ? "?" : "&") +
      "q=" + encodeURIComponent(q) + "&lang=" + encodeURIComponent(apiLang(lang)) + "&limit=24";
    if (game) url += "&game=" + encodeURIComponent(game);
    return url;
  }

  /* 알림 설정 정제: 허용 키만 남긴다(PII·모르는 키 제거).
     로컬 저장 형식({v,master,topics})과 API 응답 래퍼({preferences|data:{...}},
     enabled 별칭, topics 배열)를 모두 같은 형태로 정규화한다. */
  function sanitizeNotify(raw) {
    var out = { v: 1, master: false, topics: {} };
    TOPICS.forEach(function (k) { out.topics[k] = false; });
    var src = raw;
    if (src && typeof src === "object" && !Array.isArray(src)) {
      if (src.preferences && typeof src.preferences === "object") src = src.preferences;
      else if (src.data && typeof src.data === "object" && !Array.isArray(src.data)) src = src.data;
    }
    if (src && typeof src === "object" && !Array.isArray(src)) {
      out.master = src.master === true || src.enabled === true;
      if (Array.isArray(src.topics)) {
        TOPICS.forEach(function (k) { out.topics[k] = src.topics.indexOf(k) !== -1; });
      } else if (src.topics && typeof src.topics === "object") {
        TOPICS.forEach(function (k) { out.topics[k] = src.topics[k] === true; });
      }
    }
    return out;
  }
  /* PUT /api/alerts/preferences 본문: 불리언만. PII 키가 섞일 수 없게 여기서 만든다. */
  function alertPreferencesPayload(state) {
    var s = sanitizeNotify(state);
    return { v: 1, master: s.master, topics: s.topics };
  }
  /* 게이트: 마스터가 꺼져 있으면 어떤 주제도 켜진 것으로 치지 않는다. */
  function effectiveTopics(state) {
    var s = sanitizeNotify(state), out = {};
    TOPICS.forEach(function (k) { out[k] = s.master && s.topics[k]; });
    return out;
  }

  /* 가챠 수학 불변식. 입력이 틀리면 확률을 만들지 않고 실패 항목만 돌려준다. */
  function checkGacha(input) {
    var rate = Number(input && input.ratePct) / 100;
    var pity = Number(input && input.pity);
    var pulls = Number(input && input.pulls);
    var guaranteed = !!(input && input.guaranteed);
    var checks = [
      { id: "rateRange", status: rate > 0 && rate <= 1 ? "pass" : "fail" },
      { id: "pityInt", status: Number.isInteger(pity) && pity >= 1 ? "pass" : "fail" },
      { id: "pullsInt", status: Number.isInteger(pulls) && pulls >= 0 ? "pass" : "fail" }
    ];
    var ok = checks.every(function (c) { return c.status === "pass"; });
    var prob = null;
    if (ok) {
      var certain = (guaranteed && pulls >= pity) || (rate >= 1 && pulls >= 1);
      prob = certain ? 1 : 1 - Math.pow(1 - rate, pulls);
      /* 확정 조건이 아니면 부동소수점 반올림으로 100%가 되지 않게 한다. */
      if (!certain && prob >= 1) prob = 1 - 1e-12;
      checks.push({ id: "probRange", status: prob >= 0 && prob <= 1 ? "pass" : "fail" });
      if (guaranteed) {
        /* 천장에 닿기 전에는 통과가 아니라 미확인이다(입력한 확정 가정을 검증한 게 아님). */
        checks.push({ id: "pityGuarantee",
                      status: pulls >= pity ? (prob === 1 ? "pass" : "fail") : "pending" });
      }
    }
    return { ok: ok, prob: prob, checks: checks };
  }

  /* 확률 표시: 반올림으로 100.00%/0.00%인 것처럼 보이지 않게 한다. */
  function formatProb(prob) {
    var pct = prob * 100;
    if (prob >= 1) return "100.00%";
    if (prob <= 0) return "0.00%";
    if (pct >= 99.995) return ">99.99%";
    if (pct < 0.005) return "<0.01%";
    return pct.toFixed(2) + "%";
  }

  /* 출시일(날짜) 또는 미공지 표기가 실제로 있는지. "출시 예정"만으로는 부족하다. */
  function releaseMarked(text) {
    return /\d{4}\s*[-./년]\s*\d{1,2}\s*[-./월]\s*\d{1,2}|미공지|미발표|unannounced|not announced|未公布|尚未公布/i
      .test(String(text || ""));
  }

  /* A 검증기 출력 정제: 라벨은 문자열만. pending·알 수 없는 상태는 버리지 않고
     미확인으로 보여준다 — 지우면 통과 항목만 남아 전부 통과한 것처럼 보인다. */
  function sanitizeValidation(payload) {
    var rows = payload && Array.isArray(payload.checks) ? payload.checks : [];
    return rows.slice(0, 30).filter(function (r) {
      return r && typeof r.label === "string" && r.label.trim();
    }).map(function (r) {
      var status = String(r.status || "").toLowerCase();
      if (["pass", "warn", "fail"].indexOf(status) === -1) status = "pending";
      return { label: r.label.trim(), status: status,
               detail: typeof r.detail === "string" ? r.detail : "" };
    });
  }

  var api = {
    STRINGS: STRINGS, TOPICS: TOPICS, NOTIFY_KEY: NOTIFY_KEY,
    SEARCH_API_PATH: SEARCH_API_PATH, ALERTS_API_PATH: ALERTS_API_PATH,
    pickLang: pickLang, initials: initials, escapeHtml: escapeHtml,
    entrySlug: entrySlug, entryInGame: entryInGame, filterByGame: filterByGame,
    gameTitles: gameTitles, gameOptions: gameOptions,
    safeUrl: safeUrl, sanitizeApiResults: sanitizeApiResults,
    isUsableApiPayload: isUsableApiPayload, apiUrlFrom: apiUrlFrom,
    buildSearchUrl: buildSearchUrl,
    sanitizeNotify: sanitizeNotify, effectiveTopics: effectiveTopics,
    alertPreferencesPayload: alertPreferencesPayload,
    checkGacha: checkGacha, sanitizeValidation: sanitizeValidation,
    formatProb: formatProb, releaseMarked: releaseMarked
  };
  if (typeof window !== "undefined") window.Nexa175176b = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof document === "undefined") return;

  var lang = pickLang(document.body && document.body.getAttribute("data-lang"));
  var t = STRINGS[lang];

  function statusBadge(status) {
    var label = status === "pass" ? t.pass : status === "warn" ? t.warn
      : status === "pending" ? t.pending : t.fail;
    return '<span class="nx175-badge is-' + status + '">' + label + "</span>";
  }
  function checkList(rows) {
    return '<ul class="nx175-checks">' + rows.map(function (r) {
      return "<li>" + statusBadge(r.status) + "<span>" + escapeHtml(r.label) +
        (r.detail ? "<small>" + escapeHtml(r.detail) + "</small>" : "") + "</span></li>";
    }).join("") + "</ul>";
  }

  /* ------------------------------------------------ 175-B 통합 검색 레이어 */
  function metaContent(name) {
    var meta = document.querySelector('meta[name="' + name + '"]');
    return meta ? String(meta.getAttribute("content") || "") : null;
  }
  function searchApiUrl() {
    return apiUrlFrom(window.NEXA_SEARCH_API, metaContent("nexa-search-api"), SEARCH_API_PATH);
  }
  function alertsApiUrl() {
    return apiUrlFrom(window.NEXA_ALERTS_API, metaContent("nexa-alerts-api"), ALERTS_API_PATH);
  }
  var searchApiDown = false; /* 정적 배포에서 404를 검색마다 반복하지 않는다 */

  document.querySelectorAll("[data-search-box]").forEach(function (root) {
    var input = root.querySelector("[data-search-input]");
    var panel = root.querySelector("[data-search-panel]");
    if (!input || !panel || root.querySelector("[data-nx175-search]")) return;
    var apiUrl = searchApiUrl();
    var bar = document.createElement("div");
    bar.className = "nx175-searchbar";
    bar.setAttribute("data-nx175-search", "");
    bar.innerHTML =
      '<label class="nx175-game-label">' + escapeHtml(t.gameFilter) +
      '<select class="nx175-game" data-nx175-game aria-label="' + escapeHtml(t.gameFilter) + '">' +
      '<option value="">' + escapeHtml(t.gameAll) + "</option></select></label>" +
      '<span class="nx175-src" data-nx175-src role="status" aria-live="polite" hidden></span>';
    var box = document.createElement("div");
    box.className = "nx175-results";
    box.setAttribute("data-nx175-results", "");
    box.hidden = true;
    panel.appendChild(bar); /* 182-B: CLS 방지, 시각 순서는 CSS order */
    panel.appendChild(box);

    var select = bar.querySelector("[data-nx175-game]");
    var src = bar.querySelector("[data-nx175-src]");
    var entries = null, timer = null, seq = 0;

    function loadEntries() {
      if (entries) return Promise.resolve(entries);
      var mir = window.__MIRSEARCH__;
      if (!mir || !mir.load) return Promise.reject(new Error("no local index"));
      return mir.load().then(function (rows) {
        entries = rows;
        gameOptions(rows).forEach(function (game) {
          var opt = document.createElement("option");
          opt.value = game.value; opt.textContent = game.label; select.appendChild(opt);
        });
        return rows;
      });
    }
    function render(rows, sourceLabel) {
      src.hidden = false; src.textContent = sourceLabel;
      box.hidden = false;
      box.innerHTML = rows.length
        ? '<ul class="nx175-list">' + rows.map(function (r) {
            return '<li><a href="' + escapeHtml(safeUrl(r.url) || "#") + '"><strong>' +
              escapeHtml(r.title) + "</strong>" +
              (r.badge ? '<span class="nx175-badge" data-cat="' + escapeHtml(r.type || r.game || "") + '">' + escapeHtml(r.badge) + "</span>" : "") +
              (r.sub ? "<small>" + escapeHtml(r.sub) + "</small>" : "") + "</a></li>";
          }).join("") + "</ul>"
        : '<p class="nx175-empty">' + escapeHtml(t.noResults) +
          (select.value ? ' <button type="button" class="nx175-btn" data-nx175-clear>' +
            escapeHtml(t.clearFilter) + "</button>" : "") + "</p>";
    }
    function localSearch(q, game, label) {
      return loadEntries().then(function (rows) {
        var mir = window.__MIRSEARCH__;
        var found = mir && mir.filter ? mir.filter(rows, q, lang, null, 24) : rows;
        render(filterByGame(found, game).slice(0, 10), label);
      }).catch(function () { render([], label); });
    }
    function hideLayer() { box.hidden = true; src.hidden = true; }
    function fallback(q, game) {
      /* 필터가 없으면 search.js 로컬 결과가 이미 보이므로 중복 박스를 띄우지 않는다. */
      if (!game) { hideLayer(); return; }
      localSearch(q, game, t.srcFallback); /* API 실패 시 로컬 폴백 + 명시 */
    }
    function run() {
      var q = String(input.value || "").trim();
      var game = select.value || "";
      var mine = ++seq;
      if (!q) { hideLayer(); return; }
      if (!apiUrl) { /* 명시적으로 끈 경우: 필터 있을 때만 로컬 레이어 표시 */
        if (game) localSearch(q, game, t.srcLocal); else hideLayer();
        return;
      }
      if (searchApiDown) { fallback(q, game); return; }
      var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
      var killer = ctrl ? setTimeout(function () { ctrl.abort(); }, 2500) : null;
      fetch(buildSearchUrl(apiUrl, q, game, lang),
            { credentials: "same-origin", headers: { Accept: "application/json" },
              signal: ctrl ? ctrl.signal : undefined })
        .then(function (res) { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
        .then(function (payload) {
          if (killer) clearTimeout(killer);
          if (mine !== seq) return;
          if (!isUsableApiPayload(payload)) throw new Error("bad payload");
          render(sanitizeApiResults(payload, lang), t.srcApi);
        })
        .catch(function () {
          if (killer) clearTimeout(killer);
          searchApiDown = true;
          if (mine !== seq) return;
          fallback(q, game);
        });
    }
    function schedule() { clearTimeout(timer); timer = setTimeout(run, 150); }
    input.addEventListener("input", schedule);
    input.addEventListener("focus", function () { loadEntries().catch(function () {}); });
    select.addEventListener("change", run);
    box.addEventListener("click", function (ev) {
      if (ev.target && ev.target.closest && ev.target.closest("[data-nx175-clear]")) {
        select.value = ""; run(); input.focus();
      }
    });
  });

  /* ------------------------------------------------ 175-B 알림 설정 (MY) */
  var notifyMount = document.querySelector("[data-nx175-notify]");
  var isMy = /\/my\/?$/.test(window.location.pathname);
  if (notifyMount || isMy) {
    var host = notifyMount || document.querySelector("main");
    if (host && !document.querySelector("[data-nx175-notify-card]")) {
      var state = sanitizeNotify(null);
      var hadLocal = false;
      try {
        var saved = window.localStorage.getItem(NOTIFY_KEY);
        hadLocal = saved !== null;
        state = sanitizeNotify(JSON.parse(saved || "null"));
      } catch (e) {}
      var alertsUrl = alertsApiUrl();
      var alertsDown = !alertsUrl;
      var syncState = alertsUrl ? "syncing" : "local";
      var card = document.createElement("section");
      card.className = "nx175-card";
      card.setAttribute("data-nx175-notify-card", "");
      card.setAttribute("aria-label", t.notifyTitle);
      function permText() {
        if (!("Notification" in window)) return t.permNone;
        if (Notification.permission === "granted") return t.permGranted;
        if (Notification.permission === "denied") return t.permDenied;
        return t.permDefault;
      }
      function renderNotify() {
        var eff = effectiveTopics(state);
        card.innerHTML =
          '<h2 class="nx175-title">' + escapeHtml(t.notifyTitle) + "</h2>" +
          '<p class="nx175-sub">' + escapeHtml(t.notifySub) + "</p>" +
          '<label class="nx175-row is-master"><input type="checkbox" data-nx175-master' +
          (state.master ? " checked" : "") + "><span>" + escapeHtml(t.master) + "</span></label>" +
          TOPICS.map(function (k) {
            return '<label class="nx175-row"><input type="checkbox" data-nx175-topic="' + k + '"' +
              (state.topics[k] ? " checked" : "") + (state.master ? "" : " disabled") +
              "><span>" + escapeHtml(t.topics[k]) + "</span>" +
              (eff[k] ? statusBadge("pass") : "") + "</label>";
          }).join("") +
          '<p class="nx175-perm" data-nx175-sync role="status">' + escapeHtml(syncText()) + "</p>" +
          '<p class="nx175-perm" role="status">' + escapeHtml(permText()) + "</p>" +
          ("Notification" in window && Notification.permission === "default"
            ? '<button type="button" class="nx175-btn" data-nx175-perm>' + escapeHtml(t.permAsk) + "</button>" : "");
      }
      function syncText() {
        return syncState === "server" ? t.syncServer : syncState === "syncing" ? t.syncing : t.syncLocal;
      }
      function setSync(next) {
        syncState = next;
        var el = card.querySelector("[data-nx175-sync]");
        if (el) el.textContent = syncText();
      }
      function saveLocal() {
        try { window.localStorage.setItem(NOTIFY_KEY, JSON.stringify(state)); } catch (err) {}
      }
      function fetchJson(url, options) {
        var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
        var killer = ctrl ? setTimeout(function () { ctrl.abort(); }, 2500) : null;
        var opts = options || {};
        opts.credentials = "same-origin";
        opts.headers = Object.assign({ Accept: "application/json" }, opts.headers || {});
        if (ctrl) opts.signal = ctrl.signal;
        return fetch(url, opts).then(function (res) {
          if (killer) clearTimeout(killer);
          if (!res.ok) throw new Error("HTTP " + res.status);
          return res.json().catch(function () { return {}; });
        }).catch(function (err) { if (killer) clearTimeout(killer); throw err; });
      }
      function syncPut() {
        if (alertsDown) { setSync("local"); return; }
        setSync("syncing");
        fetchJson(alertsUrl, { method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(alertPreferencesPayload(state)) })
          .then(function () { setSync("server"); })
          .catch(function () { alertsDown = true; setSync("local"); });
      }
      card.addEventListener("change", function (e) {
        var el = e.target;
        if (el.hasAttribute("data-nx175-master")) state.master = !!el.checked;
        else if (el.getAttribute("data-nx175-topic")) state.topics[el.getAttribute("data-nx175-topic")] = !!el.checked;
        else return;
        state = sanitizeNotify(state);
        hadLocal = true;
        saveLocal();
        renderNotify();
        syncPut(); /* 실패해도 로컬 저장은 유지되고 상태 문구로 알린다 */
      });
      card.addEventListener("click", function (e) {
        if (e.target.hasAttribute && e.target.hasAttribute("data-nx175-perm") && "Notification" in window) {
          Notification.requestPermission().then(renderNotify).catch(renderNotify);
        }
      });
      renderNotify();
      host.appendChild(card);
      if (alertsUrl) {
        fetchJson(alertsUrl, { method: "GET" }).then(function (payload) {
          var known = payload && typeof payload === "object" &&
            ("preferences" in payload || "data" in payload || "master" in payload ||
             "enabled" in payload || "topics" in payload);
          if (!known || payload.ok === false) throw new Error("bad payload");
          if (!hadLocal) { /* 로컬 설정이 없을 때만 서버 값을 받아들인다 */
            state = sanitizeNotify(payload);
            saveLocal();
            renderNotify();
          }
          if (hadLocal) syncPut(); else setSync("server");
        }).catch(function () { alertsDown = true; setSync("local"); });
      }
    }
  }

  /* ------------------------------------------------ 176-B 검증 결과 표시 */
  var isAnanta = (document.body && document.body.getAttribute("data-game") === "ananta") ||
    window.location.pathname.indexOf("/ananta/") !== -1;
  var valMount = document.querySelector("[data-nx176-validation]");
  if ((isAnanta || valMount) && !document.querySelector("[data-nx176-card]")) {
    var main = valMount || document.querySelector("main");
    if (main) {
      var rows = sanitizeValidation(window.NEXA_176_VALIDATION);
      var fallback = !rows.length;
      if (fallback) {
        /* A 출력이 없으면 DOM에서 확인되는 사실만 점검하고, 그 한계를 화면에 밝힌다. */
        var official = !!document.querySelector('a[href*="anantagame.com"]');
        var text = document.body ? document.body.textContent : "";
        rows = [
          { label: t.checks.official, status: official ? "pass" : "warn", detail: "" },
          { label: t.checks.unannounced, status: releaseMarked(text) ? "pass" : "warn", detail: "" }
        ];
      }
      var vcard = document.createElement("section");
      vcard.className = "nx175-card";
      vcard.setAttribute("data-nx176-card", "");
      vcard.setAttribute("aria-label", t.valTitle);
      vcard.innerHTML = '<h2 class="nx175-title">' + escapeHtml(t.valTitle) + "</h2>" +
        (fallback ? '<p class="nx175-sub">' + escapeHtml(t.valSubFallback) + "</p>" : "") +
        checkList(rows);
      main.appendChild(vcard);
    }
  }

  /* 가챠 카드는 명시 마운트에만. ANANTA는 캐릭터 가챠가 없다고 보도된 게임이라
     허브·무기 계산기에 천장 카드를 얹으면 가챠가 있는 것처럼 보인다. */
  var gachaMount = document.querySelector("[data-nx176-gacha]");
  if (gachaMount && !document.querySelector("[data-nx176-gacha-card]")) {
    var ghost = gachaMount || document.querySelector("main");
    if (ghost) {
      var gcard = document.createElement("section");
      gcard.className = "nx175-card";
      gcard.setAttribute("data-nx176-gacha-card", "");
      gcard.setAttribute("aria-label", t.gachaTitle);
      gcard.innerHTML =
        '<h2 class="nx175-title">' + escapeHtml(t.gachaTitle) + "</h2>" +
        '<p class="nx175-sub">' + escapeHtml(t.gachaSub) + "</p>" +
        '<div class="nx175-grid">' +
        '<label>' + escapeHtml(t.rate) + '<input type="number" min="0" max="100" step="0.01" data-nx176-rate inputmode="decimal"></label>' +
        '<label>' + escapeHtml(t.pity) + '<input type="number" min="1" step="1" data-nx176-pity inputmode="numeric"></label>' +
        '<label>' + escapeHtml(t.pulls) + '<input type="number" min="0" step="1" data-nx176-pulls inputmode="numeric"></label>' +
        '<label class="nx175-row"><input type="checkbox" data-nx176-guaranteed><span>' +
        escapeHtml(t.guaranteed) + "</span></label></div>" +
        '<div data-nx176-out aria-live="polite"></div>';
      var out = gcard.querySelector("[data-nx176-out]");
      function renderGacha() {
        var val = function (sel) { return gcard.querySelector(sel).value; };
        if (!val("[data-nx176-rate]") && !val("[data-nx176-pity]") && !val("[data-nx176-pulls]")) {
          out.innerHTML = ""; return;
        }
        var r = checkGacha({
          ratePct: val("[data-nx176-rate]"), pity: val("[data-nx176-pity]"),
          pulls: val("[data-nx176-pulls]"),
          guaranteed: gcard.querySelector("[data-nx176-guaranteed]").checked
        });
        out.innerHTML =
          (r.prob === null ? "" : '<p class="nx175-prob">' + escapeHtml(t.prob) + ": <strong>" +
            formatProb(r.prob) + "</strong></p>") +
          checkList(r.checks.map(function (c) {
            return { label: t.checks[c.id] || c.id, status: c.status, detail: "" };
          }));
      }
      gcard.addEventListener("input", renderGacha);
      gcard.addEventListener("change", renderGacha);
      ghost.appendChild(gcard);
    }
  }
})();
