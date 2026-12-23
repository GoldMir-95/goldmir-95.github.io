/* 094-B 인페이지 계산 순수 함수 테스트: node tests/094b/tool-pages.test.js
   데이터는 허브 원본 JSON 블록에서 직접 읽습니다(기대값만 손으로 고정). */
"use strict";
const fs = require("fs");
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
function block(hub, id) {
  const html = fs.readFileSync(path.join(ROOT, "site/extra", hub, "index.html"), "utf8");
  return JSON.parse(html.match(new RegExp('<script[^>]*id="' + id + '"[^>]*>([\\s\\S]*?)</script>'))[1]);
}

/* TFT */
const tft = block("tft", "tft-data");
eq("bow+rod", api.tftCombo(tft, "bow", "rod").n, "구인수의 격노검");
eq("rod+bow 순서무관", api.tftCombo(tft, "rod", "bow").n, "구인수의 격노검");
eq("bf+bf", api.tftCombo(tft, "bf", "bf").n, "죽음의 검");
eq("glove+glove", api.tftCombo(tft, "glove", "glove").n, "도적의 장갑");
eq("vest+cloak", api.tftCombo(tft, "vest", "cloak").n, "가고일 돌갑옷");
let seen = {};
tft.components.forEach(a => tft.components.forEach(b => {
  const it = api.tftCombo(tft, a.k, b.k);
  seen[it.n] = (seen[it.n] || 0) + 1;
}));
eq("64입력→36종", Object.keys(seen).length, 36);
eq("대각선 1회", seen["죽음의 검"], 1);
eq("비대각선 2회", seen["구인수의 격노검"], 2);
eq("bow1+glove1 제작", api.tftCraftable(tft, { bow: 1, glove: 1 }).map(i => i.n), ["최후의 속삭임"]);
eq("bow1+glove1 하나만더", api.tftNear(tft, { bow: 1, glove: 1 }).length, 14);
eq("bf1 제작없음", api.tftCraftable(tft, { bf: 1 }).length, 0);
eq("bf2 제작", api.tftCraftable(tft, { bf: 2 }).map(i => i.n), ["죽음의 검"]);
eq("vest+cloak+belt 제작", api.tftCraftable(tft, { vest: 1, cloak: 1, belt: 1 }).map(i => i.n).sort(),
   ["가고일 돌갑옷", "저녁갑주", "태양불꽃 망토"].sort());
eq("inv 파싱", api.parseInv("bow1.glove1.xxx2.bow9", tft.components.map(c => c.k)),
   { bow: 1, glove: 1 });

/* 원신 */
const gi = block("genshin", "genshin-data");
eq("물→불 증발", api.genshinMatch(gi, "hydro", "pyro").map(m => [m.reaction.name, m.mult]),
   [["증발", 1.5]]);
eq("불→물 증발", api.genshinMatch(gi, "pyro", "hydro").map(m => [m.reaction.name, m.mult]),
   [["증발", 2.0]]);
eq("얼음→불 융해", api.genshinMatch(gi, "cryo", "pyro").map(m => [m.reaction.name, m.mult]),
   [["융해", 2.0]]);
eq("불→얼음 융해", api.genshinMatch(gi, "pyro", "cryo").map(m => [m.reaction.name, m.mult]),
   [["융해", 1.5]]);
eq("EM200 증폭보너스", Math.round(api.emBonus(gi.em_bonus.amplifying, 200) * 10000), 3475);
eq("국가대표 공명", api.genshinResonance(gi, ["pyro", "pyro", "hydro", "anemo"]).map(r => r.name),
   ["열정의 불"]);
eq("국가대표 반응", api.genshinPossible(gi, { pyro: 1, hydro: 1, anemo: 1 }).map(r => r.name),
   ["증발", "확산"]);
eq("물없는 만개 없음",
   api.genshinPossible(gi, { dendro: 1, electro: 1 }).map(r => r.name).includes("만개"), false);
eq("뒤엉킨 수호", api.genshinResonance(gi, ["pyro", "hydro", "cryo", "electro"]).map(r => r.name),
   ["뒤엉킨 수호"]);

/* 포켓몬 */
const pkm = block("pokemon", "pkm-data");
const b1 = api.pokemonBuckets(pkm, ["물", "페어리"]);
eq("물페어리 x2", b1["2"], ["전기", "풀", "독"]);
eq("물페어리 x0", b1["0"], ["드래곤"]);
eq("드래곤땅 x4", api.pokemonBuckets(pkm, ["드래곤", "땅"])["4"], ["얼음"]);
eq("비행땅 전기 x0 지배", api.pokemonBuckets(pkm, ["비행", "땅"])["0"], ["전기", "땅"]);
eq("풀강철 얼음 상쇄", api.pokemonBuckets(pkm, ["풀", "강철"])["1"].includes("얼음"), true);
eq("물페어리 자속", api.pokemonOffense(pkm, ["물", "페어리"]),
   { strong: ["불꽃", "격투", "땅", "바위", "드래곤", "악"], blocked: [] });

console.log(`094b JS: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
