/* 168~169-B — 검색 0건 클러스터 제안 + 운영 상태(장애 복구 검증 항목) 카드.
   수치·상태 날조 없음: 제안은 입력 검색어의 결정적 변형만, 운영 카드는 검증 항목 목록과
   실제 fetch 결과(매니페스트 유무·항목 수)만 표시한다. 없는 요소는 조용히 건너뜀. */
(function () {
  "use strict";

  /* 168-A cluster_zero_queries.py 와 같은 규칙의 부분집합: 공백 제거(squish)·토막 분리 */
  function squish(q) { return String(q || "").replace(/[\s·,./|(){}'"’\-_:;+]+/g, ""); }
  function variants(query) {
    var q = String(query || "").trim();
    if (!q) return [];
    var out = [];
    var push = function (v) { v = (v || "").trim(); if (v && v !== q && out.indexOf(v) < 0) out.push(v); };
    push(squish(q));                       /* 띄어쓰기 변형: "첫 신호" → "첫신호" */
    q.split(/\s+/).forEach(push);          /* 토막별 재검색 */
    return out.slice(0, 4);
  }

  /* 169-A scripts/test_disaster_recovery.py 의 4대 시나리오 이름(합격 주장 아님, 검증 항목) */
  var RECOVERY_ITEMS = [
    "Sheets 장애 시 캐시 폴백",
    "검색 저장 장애 시 무중단 폴백",
    "손상 JSON 빌드 차단",
    "오버레이 번들 용량 가드"
  ];

  /* 179-B: 179-A 프리플라이트 게이트 중 화면에서 확인할 수 있는 항목만.
     합격 주장이 아니라 배포 전 검증 체크리스트다(169-B 복구 항목과 중복 없음). */
  var PREFLIGHT_ITEMS = [
    "홈 CLS 0.1 미만 (모바일·데스크톱, 신규·기존 방문자)",
    "빌드·검사 오류 0 · 경고 0",
    "운영 반영 화면 확인 (빈칸·0명·겹침 없음)"
  ];

  if (typeof module !== "undefined" && module.exports) {
    module.exports = { squish: squish, variants: variants, RECOVERY_ITEMS: RECOVERY_ITEMS, PREFLIGHT_ITEMS: PREFLIGHT_ITEMS };
    return;
  }
  if (typeof document === "undefined") return;
  var lang = document.documentElement.getAttribute("lang") || "";
  if (lang && lang.indexOf("ko") !== 0) return;

  /* (1) 검색 0건: [data-search-empty] 가 보일 때 변형 칩을 덧붙인다 */
  function decorateEmpty(empty) {
    if (!empty || empty.hidden || empty.querySelector(".nx168-cluster")) return;
    var box = empty.closest ? empty.closest("[data-search-box]") : null;
    var input = box ? box.querySelector("[data-search-input]") : null;
    var vs = variants(input ? input.value : "");
    if (!vs.length) return;
    var wrap = document.createElement("span");
    wrap.className = "nx168-cluster";
    wrap.setAttribute("data-component", "ZeroClusterSuggest");
    var label = document.createElement("span");
    label.className = "nx168-cluster-label";
    label.textContent = "비슷한 검색어로 다시 찾기";
    wrap.appendChild(label);
    vs.forEach(function (v) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "quick-chip nx168-chip"; b.textContent = v;
      b.addEventListener("click", function () {
        if (!input) return;
        input.value = v;
        input.dispatchEvent(new Event("input", { bubbles: true }));
        input.focus();
      });
      wrap.appendChild(b);
    });
    empty.appendChild(wrap);
  }
  var empties = document.querySelectorAll("[data-search-empty]");
  if (empties.length && typeof MutationObserver !== "undefined") {
    var mo = new MutationObserver(function () { empties.forEach(decorateEmpty); });
    empties.forEach(function (e) {
      mo.observe(e, { attributes: true, attributeFilter: ["hidden"], childList: true });
    });
  }

  /* (2) 운영 상태 카드: 푸터에 접힌 details 로. 매니페스트는 실제 fetch 결과만 표시 */
  function opsCard() {
    var footer = document.querySelector("footer");
    if (!footer || footer.querySelector(".nx169-ops")) return;
    var d = document.createElement("details");
    d.className = "nx169-ops";
    d.setAttribute("data-component", "OpsStatusCard");
    var sum = document.createElement("summary");
    sum.textContent = "운영 상태 · 장애 복구 검증 항목";
    d.appendChild(sum);
    var ul = document.createElement("ul");
    RECOVERY_ITEMS.forEach(function (t) {
      var li = document.createElement("li"); li.textContent = t; ul.appendChild(li);
    });
    d.appendChild(ul);
    var preHead = document.createElement("p");
    preHead.className = "nx169-manifest";
    preHead.textContent = "배포 전 프리플라이트";
    d.appendChild(preHead);
    var preUl = document.createElement("ul");
    PREFLIGHT_ITEMS.forEach(function (t) {
      var li = document.createElement("li"); li.textContent = t; preUl.appendChild(li);
    });
    d.appendChild(preUl);
    var p = document.createElement("p");
    p.className = "nx169-manifest";
    p.textContent = "데이터 매니페스트 확인 중…";
    d.appendChild(p);
    footer.appendChild(d);

    var script = document.querySelector('script[src*="nexa-168-169b.js"]');
    var base = script ? script.getAttribute("src").split("/assets/")[0] : "";
    if (typeof fetch === "undefined") { p.textContent = "데이터 매니페스트: 이 브라우저에서 확인 불가"; return; }
    fetch(base + "/data/manifest.json", { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
      .then(function (m) {
        var n = m && Array.isArray(m.files) ? m.files.length
          : m && Array.isArray(m.entries) ? m.entries.length : null;
        p.textContent = "데이터 매니페스트: 있음" + (n === null ? "" : " · 항목 " + n + "개");
      })
      .catch(function () { p.textContent = "데이터 매니페스트: 아직 없음 (168-A 병합 후 빌드 시 생성)"; });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", opsCard);
  else opsCard();
})();
