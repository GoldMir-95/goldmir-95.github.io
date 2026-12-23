/* 098-B 웨이브플레이트·스피드 순수 계산 테스트: node tests/098b/tool-pages.test.js */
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
eq("waveplate 180", api.waveplateCalc(180, 0, 240, 6, 12, 480).minutes, 360);
eq("waveplate 0", api.waveplateCalc(0, 0, 240, 6, 12, 480).minutes, 1440);
eq("waveplate full", api.waveplateCalc(240, 480, 240, 6, 12, 480).totalMinutes, 0);
eq("waveplate crystal", api.waveplateCalc(240, 0, 240, 6, 12, 480).crystalMinutes, 5760);
eq("waveplate 음수", api.waveplateCalc(-5, -1, 240, 6, 12, 480).now, 0);
eq("waveplate 초과", api.waveplateCalc(999, 9999, 240, 6, 12, 480).crystal, 480);
eq("waveplate 비수치", api.waveplateCalc("abc", "", 240, 6, 12, 480).need, 240);
eq("garchomp 무투자", api.pokemonSpeed(102, 0, 1.0), 122);
eq("garchomp 준속", api.pokemonSpeed(102, 32, 1.0), 154);
eq("garchomp 최속", api.pokemonSpeed(102, 32, 1.1), 169);
eq("garchomp 하락", api.pokemonSpeed(102, 0, 0.9), 109);
eq("gyarados 29SP", api.pokemonSpeed(81, 29, 1.1), 143);
eq("rank +1", api.pokemonSpeedRank(143, 1), 214);
eq("rank -1", api.pokemonSpeedRank(100, -1), 66);
eq("rank 초과", api.pokemonSpeedRank(100, 99), 400);
eq("SP 초과", api.pokemonSpeed(102, 99, 1.1), 169);
eq("SP 음수", api.pokemonSpeed(102, -5, 1.0), 122);
eq("비수치", api.pokemonSpeed("abc", "x", "y"), 20);
eq("없는 보정", api.pokemonSpeed(102, 32, 2.0), 154);
eq("남은 SP", api.spRemaining(32, 20, 66), 14);
eq("SP 합계 초과", api.spRemaining(32, 40, 66), -6);
console.log(`098b js: pass ${pass} fail ${fail}`);
process.exit(fail ? 1 : 0);
