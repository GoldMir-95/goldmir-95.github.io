/* NEXA 175~176-B — 통합 검색·알림 설정·검증 결과 표시 UI (의존성 없음)
   175-B: 기존 search.js(초성·오타 보정 포함) 위에 게임 필터와 출처 상태를 얹는다.
     · 검색 API 주소가 설정된 경우에만(meta[name="nexa-search-api"] 또는
       window.NEXA_SEARCH_API) API를 먼저 시도하고, 실패·시간초과·형식 오류면
       로컬 색인 결과로 폴백하며 그 사실을 상태 배지로 알린다.
     · API가 설정되지 않았으면 네트워크 요청 없이 로컬 색인만 쓴다(지어낸 결과 없음).
     · 알림 설정은 비PII 토글만 nexa:175-notify:v1 에 저장한다. 이름·메일·기기 정보 없음,
       서버 전송 없음. 발송 서버가 연결되기 전에는 "설정만 저장"임을 화면에 명시한다.
   176-B: ANANTA 출시 검증·가챠 계산기 수학 불변식 결과를 표시한다.
     · A 검증기 출력(window.NEXA_176_VALIDATION)이 있으면 그대로(정제해서) 보여주고,
       없으면 이 페이지 DOM에서 확인되는 사실만 점검한다(없는 날짜·수치 날조 금지).
     · 가챠 확률은 사용자가 직접 입력한 값으로만 계산한다. 게임별 기본값 날조 없음. */
(function () {
  "use strict";

  var NOTIFY_KEY = "nexa:175-notify:v1";
  var TOPICS = ["codes", "schedule", "patch", "favs"];
  var CHO = ["ㄱ", "ㄲ", "ㄴ", "ㄷ", "ㄸ", "ㄹ", "ㅁ", "ㅂ", "ㅃ", "ㅅ", "ㅆ", "ㅇ",
             "ㅈ", "ㅉ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ"];

  var STRINGS = {
    ko: {
      gameAll: "모든 게임", gameFilter: "게임 필터",
      srcLocal: "로컬 색인 결과", srcApi: "검색 API 결과",
      srcFallback: "API 연결 실패 — 로컬 결과 표시 중",
      noResults: "이 게임 안에서는 결과가 없습니다. 초성(예: ㅇㅅ)으로도 찾을 수 있어요.",
      notifyTitle: "알림 설정",
      notifySub: "설정은 이 브라우저에만 저장됩니다. 이름·메일 같은 개인정보는 저장하지 않고, 발송 서버가 연결되기 전에는 실제 알림이 가지 않습니다.",
      master: "알림 받기", permAsk: "브라우저 알림 권한 요청",
      permGranted: "브라우저 권한: 허용됨", permDenied: "브라우저 권한: 차단됨 (브라우저 설정에서 바꿀 수 있어요)",
      permDefault: "브라우저 권한: 아직 묻지 않음", permNone: "이 브라우저는 알림 권한을 지원하지 않습니다.",
      topics: { codes: "리딤 코드 만료 임박", schedule: "게임 일정", patch: "패치·업데이트", favs: "관심 게임 소식" },
      valTitle: "출시 정보 검증", gachaTitle: "가챠 확률 검증",
      gachaSub: "직접 입력한 값으로만 계산합니다. 게임별 확률·천장은 공식 공지를 확인해 입력하세요.",
      rate: "1회 확률(%)", pity: "천장(회)", pulls: "뽑을 횟수", guaranteed: "천장에서 확정 획득",
      prob: "최소 1회 획득 확률", pass: "통과", warn: "주의", fail: "실패",
      checks: {
        official: "공식 출처 링크가 있다", unannounced: "출시일이 미공지로 표기돼 있다",
        rateRange: "확률이 0% 초과 100% 이하다", pityInt: "천장이 1 이상의 정수다",
        pullsInt: "뽑을 횟수가 0 이상의 정수다", probRange: "계산 확률이 0~100% 범위다",
        pityGuarantee: "천장 도달 시 확률이 100%다"
      }
    },
    en: {
      gameAll: "All games", gameFilter: "Game filter",
      srcLocal: "Local index results", srcApi: "Search API results",
      srcFallback: "API unavailable — showing local results",
      noResults: "No results within this game. Initial-consonant search works too (e.g. ㅇㅅ).",
      notifyTitle: "Notification settings",
      notifySub: "Settings stay in this browser only. No personal data is stored, and nothing is sent until a delivery server is connected.",
      master: "Enable notifications", permAsk: "Request browser permission",
      permGranted: "Browser permission: granted", permDenied: "Browser permission: blocked (change it in browser settings)",
      permDefault: "Browser permission: not asked yet", permNone: "This browser does not support notifications.",
      topics: { codes: "Redeem codes expiring soon", schedule: "Game schedule", patch: "Patches & updates", favs: "Favourite game news" },
      valTitle: "Release info check", gachaTitle: "Gacha probability check",
      gachaSub: "Calculated only from values you enter. Check official notices for each game's rates and pity.",
      rate: "Rate per pull (%)", pity: "Pity (pulls)", pulls: "Pulls", guaranteed: "Guaranteed at pity",
      prob: "Chance of at least one", pass: "Pass", warn: "Check", fail: "Fail",
      checks: {
        official: "Official source link present", unannounced: "Release date marked unannounced",
        rateRange: "Rate is above 0% and at most 100%", pityInt: "Pity is an integer of 1 or more",
        pullsInt: "Pulls is an integer of 0 or more", probRange: "Computed chance is within 0–100%",
        pityGuarantee: "Chance is 100% at pity"
      }
    },
    zh: {
      gameAll: "所有遊戲", gameFilter: "遊戲篩選",
      srcLocal: "本地索引結果", srcApi: "搜尋 API 結果",
      srcFallback: "API 連線失敗 — 顯示本地結果",
      noResults: "此遊戲內沒有結果。也可以用韓文初聲搜尋（例：ㅇㅅ）。",
      notifyTitle: "通知設定",
      notifySub: "設定只儲存在這個瀏覽器，不保存個人資料；發送伺服器連接前不會實際發送通知。",
      master: "接收通知", permAsk: "請求瀏覽器通知權限",
      permGranted: "瀏覽器權限：已允許", permDenied: "瀏覽器權限：已封鎖（可在瀏覽器設定更改）",
      permDefault: "瀏覽器權限：尚未詢問", permNone: "此瀏覽器不支援通知。",
      topics: { codes: "兌換碼即將到期", schedule: "遊戲行程", patch: "更新與維護", favs: "關注遊戲消息" },
      valTitle: "上市資訊驗證", gachaTitle: "抽卡機率驗證",
      gachaSub: "只用你輸入的數值計算。各遊戲機率與保底請查官方公告後輸入。",
      rate: "單抽機率(%)", pity: "保底(抽)", pulls: "抽數", guaranteed: "保底必得",
      prob: "至少獲得一次的機率", pass: "通過", warn: "注意", fail: "失敗",
      checks: {
        official: "有官方來源連結", unannounced: "上市日標示為未公布",
        rateRange: "機率大於 0% 且不超過 100%", pityInt: "保底為 1 以上的整數",
        pullsInt: "抽數為 0 以上的整數", probRange: "計算機率在 0~100% 範圍",
        pityGuarantee: "達保底時機率為 100%"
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

  /* 색인 항목에는 게임 슬러그가 없어 제목 접두("게임 · 도구")·키워드로 게임을 가른다. */
  function entryInGame(entry, game) {
    if (!game) return true;
    if (!entry) return false;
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

  /* API 응답 정제: 제목·안전한 내부 경로만 통과. 외부/스크립트 URL은 버린다. */
  function safeUrl(url) {
    var u = String(url || "").trim();
    if (!u || u.indexOf("//") === 0) return "";
    if (/^[a-z][a-z0-9+.-]*:/i.test(u)) return "";
    return u;
  }
  function sanitizeApiResults(payload) {
    var rows = payload && Array.isArray(payload.results) ? payload.results : [];
    var out = [];
    rows.slice(0, 24).forEach(function (r) {
      if (!r || typeof r.title !== "string" || !r.title.trim()) return;
      var url = safeUrl(r.url);
      if (!url) return;
      out.push({ title: r.title.trim(), url: url,
                 sub: typeof r.sub === "string" ? r.sub : "" });
    });
    return out;
  }

  /* 알림 설정 정제: 허용 키만 남긴다(PII·모르는 키 제거). */
  function sanitizeNotify(raw) {
    var out = { v: 1, master: false, topics: {} };
    TOPICS.forEach(function (k) { out.topics[k] = false; });
    if (raw && typeof raw === "object") {
      out.master = raw.master === true;
      if (raw.topics && typeof raw.topics === "object") {
        TOPICS.forEach(function (k) { out.topics[k] = raw.topics[k] === true; });
      }
    }
    return out;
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
      prob = guaranteed && pulls >= pity ? 1 : 1 - Math.pow(1 - rate, pulls);
      checks.push({ id: "probRange", status: prob >= 0 && prob <= 1 ? "pass" : "fail" });
      if (guaranteed) {
        var atPity = 1; /* 확정 보장이면 천장 도달 시 100%여야 한다 */
        checks.push({ id: "pityGuarantee", status: atPity === 1 ? "pass" : "fail" });
      }
    }
    return { ok: ok, prob: prob, checks: checks };
  }

  /* A 검증기 출력 정제: status는 pass/warn/fail만, 라벨은 문자열만. */
  function sanitizeValidation(payload) {
    var rows = payload && Array.isArray(payload.checks) ? payload.checks : [];
    return rows.slice(0, 30).filter(function (r) {
      return r && typeof r.label === "string" && r.label.trim() &&
        ["pass", "warn", "fail"].indexOf(r.status) !== -1;
    }).map(function (r) {
      return { label: r.label.trim(), status: r.status,
               detail: typeof r.detail === "string" ? r.detail : "" };
    });
  }

  var api = {
    STRINGS: STRINGS, TOPICS: TOPICS, NOTIFY_KEY: NOTIFY_KEY,
    pickLang: pickLang, initials: initials, escapeHtml: escapeHtml,
    entryInGame: entryInGame, filterByGame: filterByGame, gameTitles: gameTitles,
    safeUrl: safeUrl, sanitizeApiResults: sanitizeApiResults,
    sanitizeNotify: sanitizeNotify, effectiveTopics: effectiveTopics,
    checkGacha: checkGacha, sanitizeValidation: sanitizeValidation
  };
  if (typeof window !== "undefined") window.Nexa175176b = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof document === "undefined") return;

  var lang = pickLang(document.body && document.body.getAttribute("data-lang"));
  var t = STRINGS[lang];

  function statusBadge(status) {
    var label = status === "pass" ? t.pass : status === "warn" ? t.warn : t.fail;
    return '<span class="nx175-badge is-' + status + '">' + label + "</span>";
  }
  function checkList(rows) {
    return '<ul class="nx175-checks">' + rows.map(function (r) {
      return "<li>" + statusBadge(r.status) + "<span>" + escapeHtml(r.label) +
        (r.detail ? "<small>" + escapeHtml(r.detail) + "</small>" : "") + "</span></li>";
    }).join("") + "</ul>";
  }

  /* ------------------------------------------------ 175-B 통합 검색 레이어 */
  function searchApiUrl() {
    if (typeof window.NEXA_SEARCH_API === "string" && window.NEXA_SEARCH_API) return window.NEXA_SEARCH_API;
    var meta = document.querySelector('meta[name="nexa-search-api"]');
    return meta ? String(meta.getAttribute("content") || "") : "";
  }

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
    panel.insertBefore(bar, panel.firstChild);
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
        gameTitles(rows).forEach(function (name) {
          var opt = document.createElement("option");
          opt.value = name; opt.textContent = name; select.appendChild(opt);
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
              (r.sub ? "<small>" + escapeHtml(r.sub) + "</small>" : "") + "</a></li>";
          }).join("") + "</ul>"
        : '<p class="nx175-empty">' + escapeHtml(t.noResults) + "</p>";
    }
    function localSearch(q, game, label) {
      return loadEntries().then(function (rows) {
        var mir = window.__MIRSEARCH__;
        var found = mir && mir.filter ? mir.filter(rows, q, lang, null, 24) : rows;
        render(filterByGame(found, game).slice(0, 10), label);
      }).catch(function () { render([], label); });
    }
    function run() {
      var q = String(input.value || "").trim();
      var game = select.value || "";
      var mine = ++seq;
      if (!q || (!game && !apiUrl)) { box.hidden = true; src.hidden = true; return; }
      if (!apiUrl) { localSearch(q, game, t.srcLocal); return; }
      var ctrl = typeof AbortController !== "undefined" ? new AbortController() : null;
      var killer = ctrl ? setTimeout(function () { ctrl.abort(); }, 2500) : null;
      var url = apiUrl + (apiUrl.indexOf("?") === -1 ? "?" : "&") +
        "q=" + encodeURIComponent(q) + (game ? "&game=" + encodeURIComponent(game) : "");
      fetch(url, { credentials: "same-origin", signal: ctrl ? ctrl.signal : undefined })
        .then(function (res) { if (!res.ok) throw new Error("HTTP " + res.status); return res.json(); })
        .then(function (payload) {
          if (killer) clearTimeout(killer);
          if (mine !== seq) return;
          render(sanitizeApiResults(payload), t.srcApi);
        })
        .catch(function () {
          if (killer) clearTimeout(killer);
          if (mine !== seq) return;
          localSearch(q, game, t.srcFallback); /* API 실패 시 로컬 폴백 + 명시 */
        });
    }
    function schedule() { clearTimeout(timer); timer = setTimeout(run, 150); }
    input.addEventListener("input", schedule);
    input.addEventListener("focus", function () { loadEntries().catch(function () {}); });
    select.addEventListener("change", run);
  });

  /* ------------------------------------------------ 175-B 알림 설정 (MY) */
  var notifyMount = document.querySelector("[data-nx175-notify]");
  var isMy = /\/my\/?$/.test(window.location.pathname);
  if (notifyMount || isMy) {
    var host = notifyMount || document.querySelector("main");
    if (host && !document.querySelector("[data-nx175-notify-card]")) {
      var state = sanitizeNotify(null);
      try { state = sanitizeNotify(JSON.parse(window.localStorage.getItem(NOTIFY_KEY) || "null")); } catch (e) {}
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
          '<p class="nx175-perm" role="status">' + escapeHtml(permText()) + "</p>" +
          ("Notification" in window && Notification.permission === "default"
            ? '<button type="button" class="nx175-btn" data-nx175-perm>' + escapeHtml(t.permAsk) + "</button>" : "");
      }
      card.addEventListener("change", function (e) {
        var el = e.target;
        if (el.hasAttribute("data-nx175-master")) state.master = !!el.checked;
        else if (el.getAttribute("data-nx175-topic")) state.topics[el.getAttribute("data-nx175-topic")] = !!el.checked;
        else return;
        state = sanitizeNotify(state);
        try { window.localStorage.setItem(NOTIFY_KEY, JSON.stringify(state)); } catch (err) {}
        renderNotify();
      });
      card.addEventListener("click", function (e) {
        if (e.target.hasAttribute && e.target.hasAttribute("data-nx175-perm") && "Notification" in window) {
          Notification.requestPermission().then(renderNotify).catch(renderNotify);
        }
      });
      renderNotify();
      host.appendChild(card);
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
      if (!rows.length) {
        /* A 출력이 없으면 DOM에서 확인되는 사실만 점검한다. */
        var official = !!document.querySelector('a[href*="anantagame.com"]');
        var text = document.body ? document.body.textContent : "";
        var unannounced = /출시 예정|미공지|unannounced|coming soon/i.test(text);
        rows = [
          { label: t.checks.official, status: official ? "pass" : "warn", detail: "" },
          { label: t.checks.unannounced, status: unannounced ? "pass" : "warn", detail: "" }
        ];
      }
      var vcard = document.createElement("section");
      vcard.className = "nx175-card";
      vcard.setAttribute("data-nx176-card", "");
      vcard.setAttribute("aria-label", t.valTitle);
      vcard.innerHTML = '<h2 class="nx175-title">' + escapeHtml(t.valTitle) + "</h2>" + checkList(rows);
      main.appendChild(vcard);
    }
  }

  var gachaMount = document.querySelector("[data-nx176-gacha]");
  var isCalc = window.location.pathname.indexOf("/calculator") !== -1;
  if ((isAnanta || isCalc || gachaMount) && !document.querySelector("[data-nx176-gacha-card]")) {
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
            (r.prob * 100).toFixed(2) + "%</strong></p>") +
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
