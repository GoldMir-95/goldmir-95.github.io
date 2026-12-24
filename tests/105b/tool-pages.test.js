/* 105-B: 스타포스·명조 튜닝 순수 함수 테스트. 실행: node tests/105b/tool-pages.test.js */
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "../..");
global.window = globalThis;
require(path.join(ROOT, "site/static/js/tool-pages.js"));
const T = global.window.NEXA_TOOL_PAGES;
function docBlock(toolId) {
  const md = fs.readFileSync(path.join(ROOT, "docs/105b-starforce-convene-data.md"), "utf8");
  const m = new RegExp("<!--\\s*102A-DATA:" + toolId + "\\s*-->\\s*```json\\s*\\n([\\s\\S]*?)\\n```").exec(md);
  assert(m, toolId);
  return JSON.parse(m[1]);
}
const sf = docBlock("maplestory-starforce-calculator");
const table = {}, divisors = {};
for (const r of sf.starforce_table) table[String(r.from)] = [r.success_pct, r.maintain_pct, r.destroy_pct];
for (const [k, v] of Object.entries(sf.cost_divisors)) divisors[k] = v;
for (const ex of sf.rules.examples) {
  const c = T.starforceCalc({ table, divisors }, ex.level, ex.from, ex.to, ex.options);
  assert.strictEqual(Math.round(c.cost), ex.expected_cost_meso, ex.scenario);
  assert.strictEqual(Math.round(c.destroy * 100) / 100, ex.expected_destroy, ex.scenario);
  assert.strictEqual(Math.round(c.tries), ex.expected_tries, ex.scenario);
  assert.strictEqual(Math.round(c.safePct * 10) / 10, ex.reach_without_destroy_pct, ex.scenario);
}
const cv = docBlock("wuwa-convene-calculator");
for (const ex of cv.rules.examples) {
  if (!["featured_resonator", "featured_weapon", "any_5star"].includes(ex.goal)) continue;
  const c = T.conveneCalc(ex.pity, ex.guaranteed, ex.goal, 80, 160);
  assert.strictEqual(c.maxPulls, ex.max_pulls, ex.scenario);
  assert.strictEqual(c.astrite, ex.astrite, ex.scenario);
}
assert.strictEqual(T.conveneCalc(0, false, "featured_resonator").maxPulls, 160);
console.log("105b tool-pages tests passed");
