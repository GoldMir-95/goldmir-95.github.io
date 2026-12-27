/* NEXA 172-B — 신규 유저 10분 온보딩 체크리스트 (홈 전용, 의존성 없음)
   · 홈(.nh-home)에서만 시작 가이드 카드를 주입한다. 다른 페이지에서는 아무것도 하지 않는다.
   · 단계는 실제 존재하는 화면만 가리킨다: 게임 목록(#games)·인기 도구(#tools)·
     리딤 코드 센터(codes/)·게임 캘린더(calendar/)·MY NEXA(my/).
   · 자동 감지는 기존 로컬 키만 읽는다: nexa:favs:v1(관심 게임)·nexa:visited:v1(최근 방문).
     나머지 단계는 링크를 누르거나 직접 체크할 때만 완료로 기록한다(추측 완료 없음).
   · 진행 상태는 nexa:172b-checklist:v1 에만 저장한다. 네트워크 전송 없음.
   · 이미 관심 게임이 있고 방문 기록이 쌓인 기존 유저에게는 새로 띄우지 않는다
     (시작한 체크리스트가 있으면 이어서 보여준다). 닫으면 작은 다시 열기 칩만 남는다. */
(function () {
  "use strict";

  var KEY = "nexa:172b-checklist:v1";
  var FAV_KEY = "nexa:favs:v1";
  var VISIT_KEY = "nexa:visited:v1";

  var STRINGS = {
    ko: {
      title: "처음 오셨나요? 10분 시작 가이드",
      sub: "다섯 가지만 둘러보면 NEXA를 바로 쓸 수 있어요. 진행 상황은 이 브라우저에만 저장됩니다.",
      progress: "{done}/{total} 완료",
      doneAll: "시작 가이드 완료! 이제 관심 게임부터 바로 확인하세요.",
      dismiss: "닫기",
      reopen: "시작 가이드 다시 보기",
      reset: "처음부터",
      auto: "자동 확인됨",
      go: "바로 가기",
      steps: [
        ["관심 게임 고르기", "아래 게임 목록에서 자주 하는 게임을 골라 즐겨찾기에 고정하세요."],
        ["인기 도구 둘러보기", "게임 허브와 계산기·티어표 같은 도구를 한 번 열어보세요."],
        ["리딤 코드 확인하기", "지금 쓸 수 있는 쿠폰이 있는지 리딤 코드 센터에서 확인하세요."],
        ["일정 챙기기", "게임 캘린더에서 업데이트·이벤트 일정을 확인하세요."],
        ["MY NEXA에서 모아보기", "고정한 게임과 할 일을 MY NEXA에서 한 번에 확인하세요."]
      ]
    },
    en: {
      title: "New here? Your 10-minute start guide",
      sub: "Five quick stops and NEXA is ready to use. Progress is saved only in this browser.",
      progress: "{done}/{total} done",
      doneAll: "Start guide complete — jump straight to your games.",
      dismiss: "Dismiss",
      reopen: "Show the start guide again",
      reset: "Start over",
      auto: "Auto-checked",
      go: "Open",
      steps: [
        ["Pick your games", "Choose the games you play from the list below and pin them as favourites."],
        ["Browse popular tools", "Open a game hub and try a tool such as a calculator or tier list."],
        ["Check redeem codes", "See which coupons are active right now in the Redeem Code Center."],
        ["Check the schedule", "Look at upcoming updates and events in the Game Calendar."],
        ["See it all in MY NEXA", "Review your pinned games and tasks together in MY NEXA."]
      ]
    },
    zh: {
      title: "第一次來？10 分鐘上手指南",
      sub: "逛完五個地方就能上手 NEXA。進度只會儲存在這個瀏覽器。",
      progress: "已完成 {done}/{total}",
      doneAll: "上手指南完成，直接去看你的遊戲吧。",
      dismiss: "關閉",
      reopen: "重新顯示上手指南",
      reset: "重新開始",
      auto: "自動確認",
      go: "前往",
      steps: [
        ["挑選關注的遊戲", "在下方遊戲列表挑選常玩的遊戲，固定到我的最愛。"],
        ["逛逛熱門工具", "打開一個遊戲中心，試試計算機或強度表等工具。"],
        ["查看兌換碼", "在兌換碼中心確認現在能用的優惠券。"],
        ["查看行程", "在遊戲行事曆確認更新與活動日期。"],
        ["在 MY NEXA 一次看", "在 MY NEXA 一起查看固定的遊戲與待辦事項。"]
      ]
    }
  };

  /* 단계 정의: href 는 홈 기준 상대 경로. auto 는 기존 로컬 키로 확인 가능한 단계만. */
  var STEPS = [
    { id: "pick", href: "#games", auto: "favs" },
    { id: "tools", href: "#tools", auto: "visited" },
    { id: "codes", href: "../codes/", auto: null },
    { id: "calendar", href: "../calendar/", auto: null },
    { id: "my", href: "../my/", auto: null }
  ];

  function pickLang(raw) {
    var v = String(raw || "").toLowerCase();
    if (v.indexOf("zh") === 0) return "zh";
    if (v.indexOf("en") === 0) return "en";
    return "ko";
  }

  function progress(doneIds) {
    var done = 0;
    STEPS.forEach(function (s) { if (doneIds && doneIds[s.id]) done += 1; });
    return { done: done, total: STEPS.length, pct: Math.round((done / STEPS.length) * 100) };
  }

  /* 기존 유저 판정: 관심 게임 1개 이상 + 방문 기록 3개 이상이면 신규로 보지 않는다. */
  function isEstablished(favCount, visitCount) {
    return favCount >= 1 && visitCount >= 3;
  }

  function readJson(storage, key, fallback) {
    try {
      var raw = storage.getItem(key);
      if (!raw) return fallback;
      var v = JSON.parse(raw);
      return v === null || v === undefined ? fallback : v;
    } catch (e) { return fallback; }
  }

  function listCount(storage, key) {
    var v = readJson(storage, key, []);
    return Array.isArray(v) ? v.length : 0;
  }

  /* 저장 상태 + 자동 감지를 합친 완료 집합. 자동 감지는 완료를 더하기만 하고 지우지 않는다. */
  function mergeDone(saved, favCount, visitCount) {
    var done = {};
    if (saved && typeof saved === "object") {
      STEPS.forEach(function (s) { if (saved[s.id]) done[s.id] = true; });
    }
    if (favCount >= 1) done.pick = true;
    if (visitCount >= 1) done.tools = true;
    return done;
  }

  var api = {
    STEPS: STEPS, STRINGS: STRINGS, KEY: KEY,
    pickLang: pickLang, progress: progress,
    isEstablished: isEstablished, mergeDone: mergeDone
  };
  if (typeof window !== "undefined") window.Nexa172b = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;

  if (typeof document === "undefined") return;
  var home = document.querySelector(".nh-home");
  if (!home || document.querySelector("[data-nx172b]")) return;
  /* 183-B: 빌드가 심은 예약 슬롯(.nx172b-slot)을 제자리에서 채운다.
     insertBefore로 #games를 밀지 않으므로 예약 높이가 어긋나도 이동이 슬롯 안에서 끝난다. */
  var slot = home.querySelector("[data-nx172b-slot]");

  var storage = window.localStorage;
  var state = readJson(storage, KEY, null);
  var favCount = listCount(storage, FAV_KEY);
  var visitCount = listCount(storage, VISIT_KEY);
  if (!state && isEstablished(favCount, visitCount)) {
    /* 조기 마커와 판정이 어긋난 경우(다른 탭에서 상태 변경) 빈 슬롯 예약을 걷는다 */
    if (slot) slot.remove();
    document.documentElement.removeAttribute("data-nx172-reserve");
    return;
  }

  var lang = pickLang(document.body && document.body.getAttribute("data-lang"));
  var t = STRINGS[lang];
  state = state && typeof state === "object" ? state : { done: {}, dismissed: false };
  state.done = mergeDone(state.done, favCount, visitCount);

  function save() {
    try { storage.setItem(KEY, JSON.stringify(state)); } catch (e) {}
  }

  var section = slot || document.createElement("section");
  section.className = "nx172b";
  section.removeAttribute("data-nx172b-slot");
  section.removeAttribute("aria-hidden");
  section.setAttribute("data-nx172b", "");
  section.setAttribute("aria-label", t.title);

  function render() {
    var p = progress(state.done);
    if (state.dismissed) {
      section.innerHTML =
        '<button type="button" class="nx172b-reopen" data-nx172b-reopen>' +
        t.reopen + " · " + t.progress.replace("{done}", p.done).replace("{total}", p.total) +
        "</button>";
      return;
    }
    var items = STEPS.map(function (s, i) {
      var checked = !!state.done[s.id];
      var auto = (s.auto === "favs" && favCount >= 1) || (s.auto === "visited" && visitCount >= 1);
      return '<li class="nx172b-step' + (checked ? " is-done" : "") + '">' +
        '<label class="nx172b-check">' +
        '<input type="checkbox" data-nx172b-step="' + s.id + '"' + (checked ? " checked" : "") + ">" +
        '<span class="nx172b-step-text"><strong>' + (i + 1) + ". " + t.steps[i][0] + "</strong>" +
        "<span>" + t.steps[i][1] + "</span>" +
        (auto && checked ? '<em class="nx172b-auto">' + t.auto + "</em>" : "") +
        "</span></label>" +
        '<a class="nx172b-go" href="' + s.href + '" data-nx172b-go="' + s.id + '">' + t.go + " →</a>" +
        "</li>";
    }).join("");
    section.innerHTML =
      '<div class="nx172b-head"><div><h2 class="nx172b-title">' + t.title + "</h2>" +
      '<p class="nx172b-sub">' + (p.done === p.total ? t.doneAll : t.sub) + "</p></div>" +
      '<button type="button" class="nx172b-dismiss" data-nx172b-dismiss aria-label="' + t.dismiss + '">×</button></div>' +
      '<div class="nx172b-bar" role="progressbar" aria-valuemin="0" aria-valuemax="' + p.total +
      '" aria-valuenow="' + p.done + '" aria-label="' +
      t.progress.replace("{done}", p.done).replace("{total}", p.total) + '">' +
      '<span style="width:' + p.pct + '%"></span></div>' +
      '<p class="nx172b-count" aria-live="polite">' +
      t.progress.replace("{done}", p.done).replace("{total}", p.total) + "</p>" +
      '<ol class="nx172b-list">' + items + "</ol>" +
      '<button type="button" class="nx172b-reset" data-nx172b-reset>' + t.reset + "</button>";
  }

  section.addEventListener("change", function (e) {
    var id = e.target && e.target.getAttribute && e.target.getAttribute("data-nx172b-step");
    if (!id) return;
    if (e.target.checked) state.done[id] = true; else delete state.done[id];
    save(); render();
  });
  section.addEventListener("click", function (e) {
    var el = e.target;
    var go = el.getAttribute && el.getAttribute("data-nx172b-go");
    if (go) { state.done[go] = true; save(); return; } /* 이동하므로 다시 그리지 않는다 */
    if (el.hasAttribute && el.hasAttribute("data-nx172b-dismiss")) {
      state.dismissed = true; save(); render();
    } else if (el.hasAttribute && el.hasAttribute("data-nx172b-reopen")) {
      state.dismissed = false; save(); render();
    } else if (el.hasAttribute && el.hasAttribute("data-nx172b-reset")) {
      state.done = mergeDone({}, favCount, visitCount); save(); render();
    }
  });

  render();
  save();
  if (!slot) { /* 슬롯 없는 구버전 HTML 캐시 폴백: 182-B대로 appendChild(상단 삽입 CLS 방지) */
    home.appendChild(section);
  }
})();
