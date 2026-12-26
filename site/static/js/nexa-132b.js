/* 132~134-B 품질 마감 공용 델타 — 없는 요소는 조용히 건너뜀, 수치 날조 없음 */
(function () {
  "use strict";
  var game = document.documentElement.getAttribute("data-nxs-game") || "";

  /* 132-B(1) 실버: 임무리스트 상위 5개를 TOP5 칩으로 (목록 실데이터에서만) */
  if (game === "silver-palace") {
    var buildTop5 = function () {
      if (document.querySelector(".nx132-top5")) return true;
      var titles = [];
      document.querySelectorAll(".mission-card h4").forEach(function (h) {
        var t = (h.textContent || "").trim();
        if (t && titles.indexOf(t) < 0) titles.push(t);
      });
      var anchor = document.getElementById("filter-row");
      if (!anchor || titles.length < 2) return false;
      var row = document.createElement("div");
      row.className = "nx132-top5";
      row.setAttribute("data-component", "MissionTop5Chips");
      var label = document.createElement("span");
      label.className = "chip-label"; label.textContent = "TOP5";
      row.appendChild(label);
      titles.slice(0, 5).forEach(function (t) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "chip"; b.textContent = t;
        b.addEventListener("click", function () {
          var input = document.getElementById("search-input");
          if (!input) return;
          input.value = t;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.focus();
        });
        row.appendChild(b);
      });
      anchor.parentNode.insertBefore(row, anchor);
      return true;
    };
    if (!buildTop5()) {
      var mo = new MutationObserver(function () { if (buildTop5()) mo.disconnect(); });
      mo.observe(document.body, { childList: true, subtree: true });
      setTimeout(function () { mo.disconnect(); }, 15000);
    }
  }

  /* 132-B(5) TFT 아코디언: Esc 로 열린 덱 상세 닫기 (Enter/Space 는 button 기본) */
  if (game === "tft") {
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      var open = document.querySelector('.dk-expand[aria-expanded="true"]');
      if (open) { open.click(); open.focus(); }
    });
  }

  /* 134-B 가이드 읽기 진행바 (가이드 본문에서만) */
  var article = document.querySelector("article.guide .guide-body");
  if (article) {
    var bar = document.createElement("div");
    bar.className = "nx134-progress";
    bar.setAttribute("role", "progressbar");
    bar.setAttribute("aria-label", "읽기 진행");
    bar.setAttribute("aria-valuemin", "0");
    bar.setAttribute("aria-valuemax", "100");
    bar.setAttribute("aria-valuenow", "0");
    bar.setAttribute("data-component", "GuideReadingProgress");
    document.body.appendChild(bar);
    var tick = function () {
      var r = article.getBoundingClientRect();
      var total = Math.max(1, r.height - window.innerHeight);
      var pct = Math.min(100, Math.max(0, Math.round((-r.top / total) * 100)));
      bar.style.width = pct + "%";
      bar.setAttribute("aria-valuenow", String(pct));
    };
    document.addEventListener("scroll", tick, { passive: true });
    tick();
  }
})();
