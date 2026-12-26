/* 145-B 한줄팁/도움이됐어요 — KPI 게이트 미확인이라 운영 미노출 로컬 프로토타입.
   게이트 통과(kpiGatePassed=true) 전에는 어떤 UI도 만들지 않는다.
   site/ 에서 이 파일을 로드하지 않으며, tests/140_146b 가 미노출을 검증한다. */
"use strict";

function escapeHtml(s) {
  return String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

var MAX_TIP_LEN = 80;

/* 팁 등록: 게이트·길이·PII·중복(같은 기기 해시) 규칙. 저장은 호출자(localStorage) 몫. */
function createTipStore(opts) {
  opts = opts || {};
  var gatePassed = !!opts.kpiGatePassed;
  var tips = [];
  var helpedBy = {}; /* tipId -> {deviceHash: true} 중복 방지 */
  return {
    isEnabled: function () { return gatePassed; },
    addTip: function (text, deviceHash) {
      if (!gatePassed) return { ok: false, reason: "gate-closed" };
      var clean = String(text || "").trim().replace(/\s+/g, " ");
      if (!clean) return { ok: false, reason: "empty" };
      if (clean.length > MAX_TIP_LEN) return { ok: false, reason: "too-long" };
      if (/[^\s@]+@[^\s@]+\.[^\s@]+/.test(clean)
          || /01[016789][-\s]?\d{3,4}[-\s]?\d{4}/.test(clean)) {
        return { ok: false, reason: "pii" };
      }
      var dup = tips.some(function (t) {
        return t.deviceHash === deviceHash && t.text === clean;
      });
      if (dup) return { ok: false, reason: "duplicate" };
      var tip = { id: "tip-" + (tips.length + 1), text: clean, deviceHash: deviceHash, helpful: 0 };
      tips.push(tip);
      return { ok: true, tip: tip };
    },
    markHelpful: function (tipId, deviceHash) {
      if (!gatePassed) return { ok: false, reason: "gate-closed" };
      var tip = tips.filter(function (t) { return t.id === tipId; })[0];
      if (!tip) return { ok: false, reason: "not-found" };
      helpedBy[tipId] = helpedBy[tipId] || {};
      if (helpedBy[tipId][deviceHash]) return { ok: false, reason: "duplicate", helpful: tip.helpful };
      helpedBy[tipId][deviceHash] = true;
      tip.helpful += 1;
      return { ok: true, helpful: tip.helpful };
    },
    /* 렌더는 항상 이스케이프된 HTML만 반환 (XSS 방지 계약) */
    renderTipsHtml: function () {
      if (!gatePassed) return "";
      return tips.map(function (t) {
        return '<li data-tip="' + escapeHtml(t.id) + '">' + escapeHtml(t.text)
          + ' <span>도움이 됐어요 ' + t.helpful + "</span></li>";
      }).join("");
    },
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { createTipStore: createTipStore, escapeHtml: escapeHtml, MAX_TIP_LEN: MAX_TIP_LEN };
}
