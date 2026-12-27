/* 168-B — 검색 0건 클러스터 제안.
   수치·상태 날조 없음: 제안은 입력 검색어의 결정적 변형만 표시한다.
   내부 운영·검증 체크리스트는 공개 화면에 렌더하지 않는다(184-B). */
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



  if (typeof module !== "undefined" && module.exports) {
    module.exports = { squish: squish, variants: variants };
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

})();
