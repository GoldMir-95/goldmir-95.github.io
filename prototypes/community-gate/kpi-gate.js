/* 143-B KPI 게이트 판정 (운영 미노출 순수 로직).
   1차 KPI: 첫 검색 브라우저 200개 이상 AND 14일 KST 재검색률 15% 이상.
   실측값이 없으면(null/undefined) 무조건 닫힘 — 수치 날조·기본 오픈 금지.
   게임별 선택적 오픈: 게임 단위 실측이 있을 때만 그 게임이 열린다. */
"use strict";

var KPI_MIN_BROWSERS = 200;
var KPI_MIN_RESEARCH_RATE = 0.15;

function evaluateKpiGate(measured) {
  if (!measured || typeof measured !== "object") {
    return { open: false, reason: "unmeasured" };
  }
  var browsers = measured.firstSearchBrowsers;
  var rate = measured.researchRate14dKst;
  if (typeof browsers !== "number" || typeof rate !== "number"
      || !isFinite(browsers) || !isFinite(rate)) {
    return { open: false, reason: "unmeasured" };
  }
  if (browsers < KPI_MIN_BROWSERS) return { open: false, reason: "browsers-below-200" };
  if (rate < KPI_MIN_RESEARCH_RATE) return { open: false, reason: "research-rate-below-15pct" };
  return { open: true, reason: "kpi-passed" };
}

/* 게임별 맵 {slug: measured} -> 열린 slug 목록. 미측정 게임은 제외. */
function openGames(measuredByGame) {
  if (!measuredByGame || typeof measuredByGame !== "object") return [];
  return Object.keys(measuredByGame).filter(function (slug) {
    return evaluateKpiGate(measuredByGame[slug]).open;
  });
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = {
    evaluateKpiGate: evaluateKpiGate, openGames: openGames,
    KPI_MIN_BROWSERS: KPI_MIN_BROWSERS, KPI_MIN_RESEARCH_RATE: KPI_MIN_RESEARCH_RATE,
  };
}
