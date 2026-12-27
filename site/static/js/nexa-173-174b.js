/* NEXA 173~174-B — 데이터 신선도 배지 (174-B) + 분석 차원 표시 보조 (173-B)
   · 174-B: 빌드가 심은 실제 날짜(data-updated="YYYY-MM-DD")가 있는 카드에만
     "오늘 갱신 / N일 전 갱신" 배지를 붙인다. 날짜가 없거나 형식이 틀리거나
     미래 날짜면 배지를 만들지 않는다(날조 금지). 31일 이상이면 주의(amber),
     91일 이상이면 오래됨(rose) 상태로 표시해 갱신 필요를 눈에 띄게 한다.
   · 173-B: 분석 차원(device_class·game_slug) 배선 자체는 chrome.js record()가
     모든 이벤트에 주입한다(동의 게이트·호스트 게이트 그대로). 이 파일은
     전송을 하지 않으며, 배지 클릭 같은 새 이벤트도 만들지 않는다.
   · 네트워크 전송 없음. localStorage 사용 없음. */
(function () {
  "use strict";

  var DAY = 86400000;
  var STRINGS = {
    ko: { today: "오늘 갱신", yesterday: "어제 갱신", days: "{n}일 전 갱신",
          stale: "{n}일 전 갱신 · 확인 필요", old: "{n}일 전 갱신 · 오래됨",
          label: "데이터 갱신일 {date}" },
    en: { today: "Updated today", yesterday: "Updated yesterday", days: "Updated {n}d ago",
          stale: "Updated {n}d ago · check needed", old: "Updated {n}d ago · stale",
          label: "Data updated {date}" },
    zh: { today: "今日更新", yesterday: "昨日更新", days: "{n} 天前更新",
          stale: "{n} 天前更新 · 需確認", old: "{n} 天前更新 · 已過時",
          label: "資料更新日 {date}" }
  };

  function pickLang(raw) {
    var v = String(raw || "").toLowerCase();
    if (v.indexOf("zh") === 0) return "zh";
    if (v.indexOf("en") === 0) return "en";
    return "ko";
  }

  /* "YYYY-MM-DD"만 허용. 그 외(빈 값·형식 오류·없는 날짜)는 null. */
  function parseDate(raw) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(raw || "").trim());
    if (!m) return null;
    var t = Date.UTC(+m[1], +m[2] - 1, +m[3]);
    var d = new Date(t);
    if (d.getUTCFullYear() !== +m[1] || d.getUTCMonth() !== +m[2] - 1 || d.getUTCDate() !== +m[3]) return null;
    return t;
  }

  /* 상태 판정: fresh(<=30일) · stale(31~90일) · old(91일+). 미래·무효는 null. */
  function freshness(raw, nowMs) {
    var t = parseDate(raw);
    if (t === null) return null;
    var today = new Date(nowMs);
    var todayUtc = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
    var days = Math.round((todayUtc - t) / DAY);
    if (days < 0) return null;
    var level = days <= 30 ? "fresh" : days <= 90 ? "stale" : "old";
    return { date: String(raw).trim(), days: days, level: level };
  }

  function badgeText(f, lang) {
    var t = STRINGS[pickLang(lang)];
    if (f.days === 0) return t.today;
    if (f.days === 1) return t.yesterday;
    var key = f.level === "fresh" ? "days" : f.level;
    return t[key].replace("{n}", f.days);
  }

  var api = { STRINGS: STRINGS, pickLang: pickLang, parseDate: parseDate,
              freshness: freshness, badgeText: badgeText };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  if (typeof document === "undefined") return;

  function init() {
    var lang = (document.body && document.body.getAttribute("data-lang")) || "ko";
    var t = STRINGS[pickLang(lang)];
    var now = Date.now();
    var cards = document.querySelectorAll("[data-updated]");
    for (var i = 0; i < cards.length; i += 1) {
      var card = cards[i];
      if (card.querySelector("[data-nx173-fresh]")) continue;
      var f = freshness(card.getAttribute("data-updated"), now);
      if (!f) continue;
      var badge = document.createElement("span");
      badge.className = "nx173-fresh is-" + f.level;
      badge.setAttribute("data-nx173-fresh", f.level);
      badge.setAttribute("aria-label", t.label.replace("{date}", f.date));
      badge.title = t.label.replace("{date}", f.date);
      badge.textContent = badgeText(f, lang);
      card.appendChild(badge);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
