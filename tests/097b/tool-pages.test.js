/* 097-B 레진·개척력 순수 계산 테스트: node tests/097b/tool-pages.test.js */
"use strict";
const path = require("path");
const ROOT = path.join(__dirname, "..", "..");
global.window = globalThis;
require(path.join(ROOT, "site/static/js/tool-pages.js"));
const api = globalThis.NEXA_TOOL_PAGES;
let pass = 0, fail = 0;
function eq(name, got, want) {
  const g = JSON.stringify(got), w = JSON.stringify(want);
  if (g === w) { pass++; } else { fail++; console.log("FAIL", name, "got", g, "want", w); }
}
eq("resin 0", api.staminaCalc(0, 200, 8).minutes, 1600);
eq("resin 150", api.staminaCalc(150, 200, 8), { now: 150, cap: 200, need: 50, minutes: 400, hours: 6, mins: 40, full: false });
eq("resin full", api.staminaCalc(200, 200, 8).full, true);
eq("resin legacy", api.staminaCalc(0, 160, 8).minutes, 1280);
eq("sr 0", api.staminaCalc(0, 300, 6).minutes, 1800);
eq("sr 180", api.staminaCalc(180, 300, 6).minutes, 720);
eq("음수", api.staminaCalc(-5, 200, 8).now, 0);
eq("초과", api.staminaCalc(999, 300, 6).now, 300);
eq("비수치", api.staminaCalc("abc", 200, 8).now, 0);
eq("빈값", api.staminaCalc("", 200, 8).now, 0);
eq("label 1600", api.durationLabel(1600), "26시간 40분");
eq("label 0", api.durationLabel(0), "가득");
eq("label 8", api.durationLabel(8), "8분");
console.log(`097b js: pass ${pass} fail ${fail}`);
process.exit(fail ? 1 : 0);
