"use strict";
/* M1-G 실버 팰리스: 25 계산기 접근성 · 26 결과 공유(개인 저장 제외) ·
   27 캐릭터·파티 정돈 · 28 기존 MY 저장 파티 호환성.
   실행: node --test tests/033b/silver-palace/m1g-silver-palace.test.js */
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const html = fs.readFileSync(
  path.join(__dirname, "..", "..", "..", "site", "extra", "silver-palace", "index.html"), "utf8");

/* 중괄호 균형으로 함수 본문을 추출한다(문자열·템플릿 안 중괄호는 이 파일 범위에서 단순 처리). */
function extract(name) {
  const start = html.indexOf("function " + name + "(");
  assert.ok(start >= 0, name + " 함수를 찾지 못함");
  let i = html.indexOf("{", start), depth = 0;
  for (; i < html.length; i++) {
    if (html[i] === "{") depth++;
    else if (html[i] === "}" && --depth === 0) return html.slice(start, i + 1);
  }
  throw new Error(name + " 본문 끝을 찾지 못함");
}

/* ---------- 25) 첫 화면 바로가기 · 44px ---------- */
test("25 히어로에 활력·천장 계산기 바로가기가 각각 있다", () => {
  assert.match(html, /data-m1g="calc-jump"/);
  assert.match(html, /onclick="goCalc\('stamina'\)">활력 완충 계산기</);
  assert.match(html, /onclick="goCalc\('pity'\)">천장 계산기</);
  assert.match(html, /id="calc-stamina"/);
  assert.match(html, /id="calc-pity"/);
  assert.match(html, /id="stamina-result" aria-live="polite"/);
  assert.match(html, /id="pity-result" aria-live="polite"/);
});
test("25 계산기 터치 영역 44px 규칙", () => {
  assert.match(html, /\.sp-calc-jump button, \.sp-share-btn \{ min-height: 44px; min-width: 44px;/);
  assert.match(html, /#tab-routine \.e66-preset \{ min-height: 44px; min-width: 44px; \}/);
  assert.match(html, /#tab-routine \.field input, #tab-routine \.field select \{ min-height: 44px; \}/);
});
test("25 goCalc는 routine 탭 전환 후 카드 이동·입력 포커스", () => {
  const calls = [];
  const els = {
    "calc-stamina": { scrollIntoView: o => calls.push(["scroll", "stamina", o.block]) },
    "calc-pity": { scrollIntoView: o => calls.push(["scroll", "pity", o.block]) },
    "stamina-input": { focus: o => calls.push(["focus", "stamina-input", o.preventScroll]) },
    "pity-banner": { focus: o => calls.push(["focus", "pity-banner", o.preventScroll]) },
  };
  const ctx = vm.createContext({
    document: { getElementById: id => els[id] },
    switchTab: t => calls.push(["tab", t]),
  });
  vm.runInContext(extract("goCalc"), ctx);
  ctx.goCalc("stamina");
  ctx.goCalc("pity");
  assert.deepEqual(calls, [
    ["tab", "routine"], ["scroll", "stamina", "start"], ["focus", "stamina-input", true],
    ["tab", "routine"], ["scroll", "pity", "start"], ["focus", "pity-banner", true],
  ]);
});

/* ---------- 26) 결과 공유 — 개인 저장/식별 정보 금지 ---------- */
function shareCtx(extra) {
  const els = {
    "stamina-input": { value: "85" },
    "stamina-result": { textContent: "완충까지 15시간 30분 · 예상 내일(12월 24일) 02:00" },
    "pity-banner": { selectedIndex: 0, options: [{ textContent: "한정 캐릭터 — 100회" }] },
    "pull-crystals": { value: "4800" },
    "pull-tickets": { value: "12" },
    "pull-stack": { value: "18" },
    "pity-result": { textContent: "보유 42회 + 누적 18회 = 60회 · 천장 100회까지 40회 부족" },
  };
  const copied = [], toasts = [];
  const ctx = vm.createContext(Object.assign({
    document: { getElementById: id => els[id] },
    /* 현재 주소에 파티 공유 해시가 있어도 공유 문구에 새면 안 된다 */
    location: { origin: "https://example.test", pathname: "/silver-palace/", hash: "#party=탐정,신데렐라" },
    navigator: {},
    calcStamina: () => {}, calcPity: () => {},
    copyText: (t, m) => copied.push([t, m]),
    showToast: m => toasts.push(m),
  }, extra || {}));
  vm.runInContext(
    ["calcShareUrl", "buildStaminaShareText", "buildPityShareText", "shareCalcResult"]
      .map(extract).join("\n"), ctx);
  return { ctx, els, copied, toasts };
}
test("26 활력 공유 문구: 입력·결과·깨끗한 주소만, 파티 해시 없음", () => {
  const { ctx, copied } = shareCtx();
  ctx.shareCalcResult("stamina");
  assert.equal(copied.length, 1);
  assert.match(copied[0][0], /현재 활력 85 \/ 240/);
  assert.match(copied[0][0], /완충까지 15시간 30분/);
  assert.match(copied[0][0], /https:\/\/example\.test\/silver-palace\/#tab-routine$/);
  assert.doesNotMatch(copied[0][0], /party=|탐정|localStorage|nexa:sp/);
});
test("26 천장 공유 문구: 공연·재화·결과만", () => {
  const { ctx, copied } = shareCtx();
  ctx.shareCalcResult("pity");
  assert.match(copied[0][0], /천장 계산 — 한정 캐릭터 — 100회/);
  assert.match(copied[0][0], /리액터 결정 4800 · 탄환 12 · 누적 18회/);
  assert.doesNotMatch(copied[0][0], /party=|nexa:sp/);
});
test("26 잘못된 활력 입력은 공유하지 않고 안내", () => {
  const { ctx, els, copied, toasts } = shareCtx();
  els["stamina-input"].value = "241";
  ctx.shareCalcResult("stamina");
  assert.equal(copied.length, 0);
  assert.match(toasts[0], /0~240/);
});
test("26 공유 코드는 localStorage를 읽지 않는다", () => {
  for (const fn of ["calcShareUrl", "buildStaminaShareText", "buildPityShareText", "shareCalcResult"]) {
    assert.doesNotMatch(extract(fn), /localStorage|ownedIds|savedParties|selectedSquad/, fn);
  }
  assert.match(html, /onclick="shareCalcResult\('stamina'\)">활력 결과 공유</);
  assert.match(html, /onclick="shareCalcResult\('pity'\)">천장 결과 공유</);
});

/* ---------- 27) 텍스트·이미지 정돈 ---------- */
test("27 파티 패널 긴 설명 축소, 핵심 고지는 유지", () => {
  const note = html.match(/<p class="card-note" id="squad-note">([\s\S]*?)<\/p>/)[1];
  assert.ok(note.length < 160, "squad-note 길이 " + note.length);
  assert.match(note, /이 브라우저에만 남습니다/);
  assert.match(note, /공식 추천이 아닌 참고용/);
});
test("27 아이콘 로드 실패 시 빈 칸이 아니라 초상 폴백", () => {
  const body = extract("upgradeSeals");
  assert.match(body, /__spSealFallback/);
  assert.doesNotMatch(body, /onerror="this\.remove\(\)"/);
});
test("27 저장 파티 행에 캐릭터 초상이 붙는다", () => {
  const body = extract("renderSavedParties");
  assert.match(body, /squad-saved-faces/);
  assert.match(body, /sealHtml\(c, "sp-seal--sm"\)/);
  assert.match(html, /\.squad-saved-row \.squad-saved-load \{ min-height: 44px; \}/);
});

/* ---------- 28) 기존 MY 저장 파티 호환성 ---------- */
test("28 localStorage 키 이름 불변", () => {
  assert.match(html, /const LS_OWNED = "nexa:sp:roster:v1";/);
  assert.match(html, /const LS_PARTY = "nexa:sp:party:v1";/);
  assert.match(html, /const LS_SQUAD2 = "nexa:sp:squad2:v1";/);
  assert.match(html, /writeStoredJson\("sp_squad", selectedSquad\)/);
});
function partyCtx(stored) {
  const store = Object.assign({}, stored);
  const ctx = vm.createContext({
    localStorage: {
      getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
    },
    ROSTER: ["탐정", "신데렐라", "벤담", "알프", "로른", "퍼소", "그림", "수잔", "페시"]
      .map(name => ({ name })),
    console,
  });
  vm.runInContext(
    'const LS_PARTY = "nexa:sp:party:v1"; const PARTY_SAVE_LIMIT = 3; let savedParties = [];\n' +
    ["readStoredJson", "writeStoredJson", "rosterByName", "sanitizeTeam",
     "loadSavedParties", "persistSavedParties", "partySignature", "savedPartyText"]
      .map(extract).join("\n"), ctx);
  return { ctx, store };
}
const load = stored => {
  const { ctx, store } = partyCtx(stored);
  ctx.loadSavedParties();
  return { saved: JSON.parse(JSON.stringify(vm.runInContext("savedParties", ctx))), ctx, store };
};
test("28 현행 형식 {members,savedAt} 그대로 읽힌다", () => {
  const { saved } = load({ "nexa:sp:party:v1":
    JSON.stringify([{ members: ["탐정", "신데렐라", "벤담", "알프"], savedAt: "2026-12-20T00:00:00.000Z" }]) });
  assert.deepEqual(saved, [{ members: ["탐정", "신데렐라", "벤담", "알프"], savedAt: "2026-12-20T00:00:00.000Z" }]);
});
test("28 2팀 형식 {teams:[1팀,2팀],savedAt} 그대로 읽힌다", () => {
  const { saved } = load({ "nexa:sp:party:v1":
    JSON.stringify([{ teams: [["탐정", "벤담"], ["로른", "퍼소"]], savedAt: "2026-12-21T00:00:00.000Z" }]) });
  assert.deepEqual(saved, [{ teams: [["탐정", "벤담"], ["로른", "퍼소"]], savedAt: "2026-12-21T00:00:00.000Z" }]);
});
test("28 구형식(이름 배열 하나 / 배열 항목)도 읽힌다", () => {
  assert.deepEqual(load({ "nexa:sp:party:v1": JSON.stringify(["탐정", "벤담"]) }).saved,
    [{ members: ["탐정", "벤담"], savedAt: "" }]);
  assert.deepEqual(load({ "nexa:sp:party:v1": JSON.stringify([["탐정", "벤담"]]) }).saved,
    [{ members: ["탐정", "벤담"], savedAt: "" }]);
});
test("28 없는 캐릭터·깨진 값은 버리고, 최대 3개 유지", () => {
  const four = [1, 2, 3, 4].map(() => ({ members: ["탐정", "없는캐릭"], savedAt: "" }));
  const { saved } = load({ "nexa:sp:party:v1": JSON.stringify(four) });
  assert.equal(saved.length, 3);
  assert.deepEqual(saved[0].members, ["탐정"]);
  assert.deepEqual(load({ "nexa:sp:party:v1": "{깨진JSON" }).saved, []);
  assert.deepEqual(load({}).saved, []);
});
test("28 읽은 뒤 다시 저장해도 같은 키·같은 형식으로 왕복한다", () => {
  const original = [
    { teams: [["탐정", "벤담"], ["로른"]], savedAt: "2026-12-21T00:00:00.000Z" },
    { members: ["신데렐라", "알프"], savedAt: "2026-12-20T00:00:00.000Z" },
  ];
  const { ctx, store } = load({ "nexa:sp:party:v1": JSON.stringify(original) });
  assert.equal(ctx.persistSavedParties(), true);
  assert.deepEqual(JSON.parse(store["nexa:sp:party:v1"]), original);
  assert.deepEqual(Object.keys(store), ["nexa:sp:party:v1"]);
});
