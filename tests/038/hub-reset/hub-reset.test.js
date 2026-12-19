/* 038 허브 초기화 통일: 실제 confirmReset/confirmTwice와 대표 초기화 함수를 추출해 실행한다.
   HUB_BASE 환경변수로 기준 트리(site/extra/<slug>/index.html)를 바꿀 수 있다(수정 전 실패 재현용). */
const fs = require("fs"), path = require("path"), vm = require("vm");
const BASE = process.env.HUB_BASE || path.resolve(__dirname, "../../..");
let pass = 0, fail = 0;
function ok(cond, name) { if (cond) { pass++; console.log("PASS " + name); } else { fail++; console.log("FAIL " + name); } }
function html(slug) { return fs.readFileSync(path.join(BASE, "site/extra", slug, "index.html"), "utf8"); }
function extract(src, marker) {
  const i = src.indexOf(marker);
  if (i < 0) return null;
  let j = src.indexOf("{", i), depth = 0;
  for (let k = j; k < src.length; k++) {
    if (src[k] === "{") depth++;
    else if (src[k] === "}") { depth--; if (!depth) return src.slice(i, k + 1); }
  }
  return null;
}

const HUBS = {
  "arc-raiders": ["resetPlan", "resetChecks"],
  "silver-palace": ["clearOwnedRoster", "clearSquad"],
  "genshin": ["clearParty", "resetRoutine"],
  "starrail": ["clearParty", "resetRoutine"],
  "wuwa": ["clearParty", "resetRoutine"],
  "maplestory": ["resetBoss", "resetSF"],
  "sts2": ["resetTier", "clearPicks"],
  "tft": ["resetCalc"],
};
const SAVED = new Set(["arc-raiders:resetPlan","arc-raiders:resetChecks","silver-palace:clearOwnedRoster","silver-palace:clearSquad",
  "genshin:clearParty","genshin:resetRoutine","starrail:clearParty","starrail:resetRoutine","wuwa:clearParty","wuwa:resetRoutine","maplestory:resetBoss"]);

for (const [slug, fns] of Object.entries(HUBS)) {
  const src = html(slug);
  const helperName = slug === "silver-palace" ? "confirmTwice" : "confirmReset";
  const helper = extract(src, "function " + helperName + "(");
  ok(!!helper, slug + " 확인 헬퍼(" + helperName + ") 존재");
  if (helper) {
    let now = 100000, ran = 0; const toasts = [];
    const ctx = { Date: { now: () => now }, showToast: m => toasts.push(m), resetToast: m => toasts.push(m),
                  pendingConfirm: { key: "", at: 0 }, console };
    vm.createContext(ctx);
    vm.runInContext("var _resetConfirm = { key: '', at: 0 };\n" + helper, ctx);
    const fn = ctx[helperName];
    fn("k1", "범위 안내: 이것만 지우고 나머지는 남습니다", () => ran++);
    ok(ran === 0 && toasts.length === 1 && /남습니다/.test(toasts[0]) && /5초/.test(toasts[0]),
       slug + " 첫 클릭은 범위 안내만, 실행 안 함");
    now += 1000; fn("k1", "범위", () => ran++);
    ok(ran === 1, slug + " 5초 안 두 번째 클릭에서 실행");
    fn("k1", "범위", () => ran++); now += 6000; fn("k1", "범위", () => ran++);
    ok(ran === 1, slug + " 5초 지나면 다시 확인 요구(취소와 동일)");
    fn("other", "범위", () => ran++);
    ok(ran === 1, slug + " 다른 초기화 버튼은 별도 확인");
  }
  for (const fn of fns) {
    const body = extract(src, "function " + fn + "(") || extract(src, "window." + fn + " = function (");
    ok(!!body && (body.includes("confirmReset(") || body.includes("confirmTwice(")),
       slug + " " + fn + " 확인 단계 경유");
    ok(!!body && /남습니다/.test(body), slug + " " + fn + " 범위 문구(남는 것 명시)");
    if (SAVED.has(slug + ":" + fn))
      ok(src.includes("초기화하지 못했어요"), slug + " " + fn + " 저장 실패 안내 존재");
  }
}

/* 대표 기능 실행 1: ARC 체크리스트 — 확인 전 유지, 확인 후 해당 키만 삭제, 저장 실패 시 복원 */
{
  const src = html("arc-raiders");
  const store = { "nexa:arc:checks:v1": JSON.stringify({ a: true }), "other-game": "keep" };
  let failWrite = false;
  const ctx = { console, Date, document: { getElementById: () => null, createElement: () => ({ style: {}, setAttribute() {} }), body: { appendChild() {} } },
    window: {}, setTimeout, clearTimeout,
    localStorage: { getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { if (failWrite) throw new Error("quota"); store[k] = v; },
      removeItem: k => { delete store[k]; } },
    renderChecks() {} };
  ctx.window = ctx; vm.createContext(ctx);
  const code = ["var CHK_KEY='nexa:arc:checks:v1'; var picks={a:true};",
    extract(src, "function resetToast("), extract(src, "function confirmReset("),
    "var _resetConfirm={key:'',at:0};",
    extract(src, "function saveChecks("), extract(src, "function resetChecks(")].join("\n");
  vm.runInContext(code, ctx);
  ctx.resetChecks();
  ok(store["nexa:arc:checks:v1"] === JSON.stringify({ a: true }), "arc 체크 첫 클릭 데이터 유지");
  ctx.resetChecks();
  ok(store["nexa:arc:checks:v1"] === "{}" && store["other-game"] === "keep", "arc 체크 확인 후 해당 범위만 삭제, 다른 게임 무영향");
  vm.runInContext("picks={b:true};", ctx); store["nexa:arc:checks:v1"] = JSON.stringify({ b: true });
  failWrite = true; ctx.resetChecks(); ctx.resetChecks();
  ok(vm.runInContext("JSON.stringify(picks)", ctx) === JSON.stringify({ b: true }) &&
     store["nexa:arc:checks:v1"] === JSON.stringify({ b: true }), "arc 체크 저장 실패 시 이전 기록 복원·성공 표시 안 함");
}

/* 대표 기능 실행 2: 원신 파티 — 저장 실패 시 편성 복원 */
{
  const src = html("genshin");
  let saveOk = true; const toasts = [];
  const ctx = { console, Date, window: {}, document: { getElementById: () => ({ hidden: false }) },
    showToast: m => toasts.push(m), renderParty() {}, saveParty: () => saveOk };
  ctx.window = ctx; vm.createContext(ctx);
  const code = ["var party=['a','b']; var _resetConfirm={key:'',at:0};",
    extract(src, "function confirmReset("),
    extract(src, "window.clearParty = function (") + ";"].join("\n");
  vm.runInContext(code, ctx);
  ctx.clearParty();
  ok(vm.runInContext("party.length", ctx) === 2, "원신 파티 첫 클릭 유지");
  saveOk = false; ctx.clearParty();
  ok(vm.runInContext("party.length", ctx) === 2 && toasts.some(m => /초기화하지 못했어요/.test(m)),
     "원신 파티 저장 실패 시 복원+실패 안내");
  saveOk = true; ctx.clearParty(); ctx.clearParty();
  ok(vm.runInContext("party.length", ctx) === 0, "원신 파티 확인 후 비워짐");
}

console.log("\n" + pass + " passed, " + fail + " failed");
process.exit(fail ? 1 : 0);
