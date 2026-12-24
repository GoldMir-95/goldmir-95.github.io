/* 099-C: 메이플 보스 결정석 · LoL 증바람 증강 티어/3택 비교 순수 함수 테스트.
   실행: node tests/099c/tool-pages.test.js */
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

const maple = extractJsonBlock("site/extra/maplestory/index.html", "maple-data");
const lol = extractJsonBlock("site/extra/lol/index.html", "lol-data");

// --- 메이플스토리 보스 결정석 ---
assert.strictEqual(maple.bosses.length, 56);
const byKey = new Map(maple.bosses.map((b, i) => [`${b.n}|${b.d}`, i]));
const idxOf = (n, d) => {
  assert(byKey.has(`${n}|${d}`), `missing boss ${n} ${d}`);
  return byKey.get(`${n}|${d}`);
};

// 13종 솔플 → 자쿰 카오스 제외, 상위 12종 합계 1억 629만
const ex13Names = [
  ["자쿰", "카오스"], ["반반", "카오스"], ["블러디퀸", "카오스"], ["피에르", "카오스"],
  ["매그너스", "하드"], ["벨룸", "카오스"], ["파풀라투스", "카오스"], ["스우", "노멀"],
  ["데미안", "노멀"], ["가디언 엔젤 슬라임", "노멀"], ["루시드", "이지"], ["윌", "이지"],
  ["루시드", "노멀"]
];
const res13 = T.mapleComputeBoss(maple.bosses, ex13Names.map(([n, d]) => idxOf(n, d)), 1);
assert.strictEqual(res13.weekCount, 13);
assert.strictEqual(res13.top.length, 12);
assert.strictEqual(res13.cut.length, 1);
assert.strictEqual(res13.cut[0].b.n, "자쿰");
assert.strictEqual(res13.cut[0].b.d, "카오스");
assert.strictEqual(Math.round(res13.sumWeek), 106290000);
assert.strictEqual(T.formatMeso(res13.sumWeek), "1억 629만");

// 하드 진 힐라 2인 → 5,000만
const jhIdx = idxOf("진 힐라", "하드");
const resJh2 = T.mapleComputeBoss(maple.bosses, [jhIdx], 2);
assert.strictEqual(T.formatMeso(resJh2.sumWeek), "5,000만");

// 림보 익스트림 6인 선택 → 최대 3인 캡 적용 → 25억
const limboIdx = idxOf("림보", "익스트림");
assert.strictEqual(T.mapleBossDivisor(maple.bosses[limboIdx], 6), 3);
const resLimbo = T.mapleComputeBoss(maple.bosses, [limboIdx], 6);
assert.strictEqual(T.formatMeso(resLimbo.sumWeek), "25억");

// 월간 검은 마법사 하드 + 익스트림 → 61억 4,500만 (주간 합계와 분리)
const bmHard = idxOf("검은 마법사", "하드");
const bmExt = idxOf("검은 마법사", "익스트림");
const resBm = T.mapleComputeBoss(maple.bosses, [bmHard, bmExt], 1);
assert.strictEqual(resBm.weekCount, 0);
assert.strictEqual(Math.round(resBm.sumWeek), 0);
assert.strictEqual(T.formatMeso(resBm.sumMonth), "61억 4,500만");

// 중복·음수·0인·9인 클램프 검증
const resClamp = T.mapleComputeBoss(maple.bosses, [jhIdx, jhIdx, -1, 999], 0);
assert.strictEqual(resClamp.party, 1);
assert.strictEqual(resClamp.weekCount, 1);
assert.strictEqual(T.mapleBossDivisor(maple.bosses[jhIdx], -5), 1);
assert.strictEqual(T.mapleBossDivisor(maple.bosses[jhIdx], 99), 6);

// --- LoL 증바람 증강 티어·3택 비교 ---
assert.strictEqual(lol.augments.length, 83);
assert.strictEqual(lol.champs.length, 24);
const augMap = Object.fromEntries(lol.augments.map((a) => [a.name, a]));
const champMap = Object.fromEntries(lol.champs.map((c) => [c.name, c]));

// 애쉬 공동 1위
const ashe = T.lolCompare3Pick(champMap["애쉬"], ["보석 건틀릿", "양손잡이", "되풀이"], augMap);
assert.strictEqual(ashe.state, "ok");
assert.strictEqual(ashe.ties, true);
assert.deepStrictEqual(ashe.best, ["보석 건틀릿", "양손잡이"]);
assert.strictEqual(T.lolGradeOf(96), "S+");
assert.strictEqual(T.lolGradeOf(90), "S");
assert.strictEqual(T.lolGradeOf(80), "A");
assert.strictEqual(T.lolGradeOf(75), "B");

// 징크스 단일 1위
const jinx = T.lolCompare3Pick(champMap["징크스"], ["양손잡이", "보석 건틀릿", "되풀이"], augMap);
assert.strictEqual(jinx.state, "ok");
assert.strictEqual(jinx.ties, false);
assert.deepStrictEqual(jinx.best, ["양손잡이"]);
assert.deepStrictEqual(jinx.ranked.map((r) => r.score), [98, 85, 75]);

// 24명 밖 챔피언 → no-champ
assert.strictEqual(T.lolCompare3Pick(null, ["보석 건틀릿", "양손잡이", "되풀이"], augMap).state, "no-champ");

// 점수 미등록 3개 → no-basis
const unranked = lol.augments.map((a) => a.name).filter((n) => !(n in champMap["애쉬"].augScores)).slice(0, 3);
assert.strictEqual(T.lolCompare3Pick(champMap["애쉬"], unranked, augMap).state, "no-basis");

// 미완성·중복 선택 방어
assert.strictEqual(T.lolCompare3Pick(champMap["애쉬"], ["보석 건틀릿", "", "되풀이"], augMap).state, "incomplete");
assert.strictEqual(T.lolCompare3Pick(champMap["애쉬"], ["보석 건틀릿", "보석 건틀릿", "되풀이"], augMap).state, "duplicate");

// 필터·정렬
const prisms = T.lolFilterAugments(lol.augments, { grade: "프리즘", sort: "pick" });
assert(prisms.length > 0 && prisms.every((a) => a.grade === "프리즘"));
for (let i = 1; i < prisms.length; i++) assert(prisms[i - 1].pick >= prisms[i].pick);

const sTier = T.lolFilterAugments(lol.augments, { tier: "S", sort: "name" });
assert(sTier.length > 0 && sTier.every((a) => a.tier === "S"));

const hit = T.lolFilterAugments(lol.augments, { q: "건틀릿" });
assert(hit.some((a) => a.name === "보석 건틀릿"));

console.log("[099-C tool-pages.js] ALL PASS");
