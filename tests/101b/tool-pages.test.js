/* 101-B: ARC 무기·로드아웃 / STS2 카드·캐릭터 순수 함수 테스트.
   실행: node tests/101b/tool-pages.test.js */
"use strict";
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "../..");
global.window = globalThis;
require(path.join(ROOT, "site/static/js/tool-pages.js"));
const T = global.window.NEXA_TOOL_PAGES;

function extractJsonBlock(relPath, id) {
  const html = fs.readFileSync(path.join(ROOT, relPath), "utf8");
  const re = new RegExp(`<script[^>]*id="${id}"[^>]*>([\\s\\S]*?)</script>`);
  const m = re.exec(html);
  assert(m, `JSON block #${id} not found in ${relPath}`);
  return JSON.parse(m[1]);
}
function extractDocBlock(toolId) {
  const md = fs.readFileSync(path.join(ROOT, "docs/100a-next-seo-data.md"), "utf8");
  const re = new RegExp("<!--\\s*100A-DATA:" + toolId + "\\s*-->\\s*```json\\s*\\n([\\s\\S]*?)\\n```");
  const m = re.exec(md);
  assert(m, `doc block ${toolId} not found`);
  return JSON.parse(m[1]);
}

const arc = extractJsonBlock("site/extra/arc-raiders/index.html", "arc-data");
const sts = extractJsonBlock("site/extra/sts2/index.html", "st-data");
const arcDoc = extractDocBlock("arc-raiders-weapon-loadout-tier");

// --- ARC 무기 비교 ---
assert.strictEqual(arc.weapons.length, 26);
const weaponMap = Object.fromEntries(arc.weapons.map((w) => [w.n, w]));
assert.strictEqual(T.arcDps(weaponMap.Torrente), 106.7);
assert.strictEqual(T.arcDps(weaponMap.Bobcat), 100.0);
assert.strictEqual(T.arcMagDmg(weaponMap.Renegade), 280.0);
assert.strictEqual(T.arcMagDmg(weaponMap.Anvil), 240.0);
for (const ex of arcDoc.compare_examples) {
  const res = T.arcCompare(ex.weapons, ex.metric, weaponMap);
  assert.strictEqual(res.state, ex.state, JSON.stringify(ex));
  assert.strictEqual(res.winner, ex.winner, JSON.stringify(ex));
  if (ex.diff != null) assert.strictEqual(res.diff, ex.diff, JSON.stringify(ex));
}
assert.strictEqual(T.arcCompare(["Dolabra", "Anvil"], "range", weaponMap).state, "missing");

// --- ARC 로드아웃 ---
for (const ex of arcDoc.planner_examples) {
  const res = T.arcLoadout(arcDoc.planner_options, weaponMap,
    ex.aug, ex.shield, ex.w1, ex.w2, ex.ammo);
  assert.strictEqual(res.state, "ok", ex.name);
  assert.strictEqual(res.weight, ex.weight, ex.name);
  assert.strictEqual(res.stacks, ex.stacks, ex.name);
  assert.strictEqual(res.compatible, ex.compatible, ex.name);
  assert.strictEqual(res.warn, ex.warn, ex.name);
  assert.strictEqual(res.secondaryAmmoDiffers, ex.secondary_ammo_differs, ex.name);
}
const def = T.arcLoadout(arcDoc.planner_options, weaponMap, "loot1", "light", "Ferro", "Stitcher", 120);
assert.strictEqual(def.weight, 6.0);
assert.strictEqual(def.warn, "none");

// --- ARC 필터 ---
const sPvp = T.arcFilterWeapons(arc.weapons, { pvp: "S", sort: "dps" });
assert(sPvp.length > 0 && sPvp.every((w) => w.pvp === "S"));
for (let i = 1; i < sPvp.length; i++) assert(T.arcDps(sPvp[i - 1]) >= T.arcDps(sPvp[i]));
assert.deepStrictEqual(
  T.arcFilterWeapons(arc.weapons, { q: "anvil" }).map((w) => w.n), ["Anvil"]);

// --- STS2 카드·캐릭터 ---
const allChars = sts.chars.concat([sts.fool]);
assert.strictEqual(sts.chars.length, 5);
assert.strictEqual(sts.fool.beta, true);
const cards = [];
for (const c of allChars) {
  for (const card of c.cards) {
    cards.push({ ...card, char: c.id, charKo: c.ko, beta: !!c.beta });
  }
}
assert.strictEqual(cards.length, 71);
assert.strictEqual(T.sts2FilterCards(cards, { tier: "S" }).length, 20);
const foolCards = T.sts2FilterCards(cards, { char: "fool" });
assert.strictEqual(foolCards.length, 6);
assert(foolCards.every((c) => c.t === "-"));
assert.deepStrictEqual(
  T.sts2FilterCards(cards, { q: "demon form" }).map((c) => c.n), ["Demon Form"]);
const byCost = T.sts2FilterCards(cards, { sort: "cost" });
assert.strictEqual(String(byCost[0].c), "0");
const summary = T.sts2DeckSummary(sts.chars[0], cards, "");
assert.deepStrictEqual(summary.sCards,
  ["Demon Form", "Corruption", "Barricade", "Dominate"]);
assert.deepStrictEqual(summary.tierCounts, { S: 4, A: 5, B: 4, "-": 0 });
assert.strictEqual(summary.arche.name, sts.chars[0].arche[0].name);

console.log("[101-B tool-pages.js] ALL PASS");
