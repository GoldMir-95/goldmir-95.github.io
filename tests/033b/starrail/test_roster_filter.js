// NEXA 033-B E (13·14·15) — 스타레일 도감 필터 실제 함수 테스트
// index.html에서 도감 구간을 추출해 합성 로스터 + DOM 스텁으로 실행한다.
"use strict";
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const html = fs.readFileSync(path.join(__dirname,"..","..","..","site","extra","starrail","index.html"), "utf8");

// ---------- 정적 구조 ----------
assert(/id="roster-empty"[^>]*role="status"/.test(html), "0건 안내에 role=status 필요");
assert(html.includes('id="roster-empty-conds"'), "적용 조건 표시 요소 필요");
assert(html.includes('id="roster-empty-clear"'), "검색어만 지우기 버튼 필요");
assert(html.includes('id="roster-empty-reset"'), "필터 전체 초기화 버튼 필요");
assert(html.includes("다른 조건을 유지했을 때"), "칩 건수 기준 명시 필요");

// ---------- 함수 추출 ----------
const start = html.indexOf("var state = { q:");
const end = html.indexOf("function renderPathSummary()");
assert(start > 0 && end > start, "도감 구간 추출 실패");
const code = html.slice(start, end);

// ---------- DOM 스텁 ----------
class FakeEl {
  constructor(id) {
    this.id = id || ""; this._innerHTML = ""; this.textContent = "";
    this.hidden = false; this.value = ""; this.attrs = {}; this.chips = [];
    this.classList = { _s: new Set(),
      toggle: (c, on) => { on ? this.classList._s.add(c) : this.classList._s.delete(c); },
      contains: (c) => this.classList._s.has(c) };
  }
  set innerHTML(v) {
    this._innerHTML = v;
    // 버튼 칩 파싱 (data-* / class / span.n)
    this.chips = [];
    const re = /<button[^>]*class="sr-chip[^"]*"[^>]*>([\s\S]*?)<\/button>/g;
    let m;
    while ((m = re.exec(v))) {
      const tag = m[0].slice(0, m[0].indexOf(">") + 1);
      const chip = new FakeEl("");
      for (const a of tag.matchAll(/(data-[\w-]+)="([^"]*)"/g)) chip.attrs[a[1]] = a[2];
      if (/class="[^"]*\bactive\b/.test(tag)) chip.classList._s.add("active");
      const n = /<span class="n">([^<]*)<\/span>/.exec(m[1]);
      chip.nEl = n ? { textContent: n[1] } : null;
      chip.querySelector = (sel) => (sel === ".n" ? chip.nEl : null);
      chip.getAttribute = (k) => (k in chip.attrs ? chip.attrs[k] : null);
      chip.setAttribute = (k, val) => { chip.attrs[k] = String(val); };
      this.chips.push(chip);
    }
  }
  get innerHTML() { return this._innerHTML; }
  querySelectorAll(sel) { return sel === ".sr-chip" ? this.chips : []; }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  focus() { documentStub.activeElement = this; }
}
const els = {};
const documentStub = {
  activeElement: null,
  getElementById(id) { return els[id] || (els[id] = new FakeEl(id)); },
};

// 합성 로스터: 파멸/화염/딜러/T0/5성, 파멸/얼음/딜러/T1/4성, 수렵/화염/버프/T0/5성
const ROSTER = [
  { id: "a", ko: "알파", en: "Alpha", path: "destruction", el: "fire", role: "dps", tier: "T0", r: 5 },
  { id: "b", ko: "베타", en: "Beta", path: "destruction", el: "ice", role: "dps", tier: "T1", r: 4 },
  { id: "c", ko: "감마", en: "Gamma", path: "hunt", el: "fire", role: "buffer", tier: "T0", r: 5 },
];
const sandbox = {
  window: {}, document: documentStub, ROSTER,
  PATH: { destruction: { ko: "파멸" }, hunt: { ko: "수렵" } },
  PATH_ORDER: ["destruction", "hunt"],
  EL: { fire: { ko: "화염", color: "#f00" }, ice: { ko: "얼음", color: "#00f" } },
  EL_ORDER: ["fire", "ice"],
  ROLE: { dps: { ko: "메인 딜러", short: "딜러" }, buffer: { ko: "버프 서포터", short: "버프" } },
  ROLE_ORDER: ["dps", "buffer"],
  TIER_ORDER: ["T0", "T1"], TIER_VAL: { T0: 6, T1: 5, NEW: 1 },
  matches: (c, q) => !q || c.ko.includes(q) || c.en.toLowerCase().includes(String(q).toLowerCase()),
  esc: (s) => String(s), pathIcon: () => "", elIcon: () => "",
  faceHtml: () => "", tierClass: () => "sr-tier", showToast: () => {},
  console,
};
sandbox.window = sandbox;
const vm = require("vm");
vm.createContext(sandbox);
vm.runInContext(code + "\n;globalThis.__api={get state(){return state},set state(v){state=v},renderFilterChips,renderRoster,visibleRoster,facetCount:typeof facetCount==='function'?facetCount:null,appliedConditions:typeof appliedConditions==='function'?appliedConditions:null};", sandbox);
const api = sandbox.__api;
const W = sandbox; // window.setFilter 등

api.renderFilterChips();
api.renderRoster();
assert.strictEqual(els["roster-shown"].textContent, "3 / 3");

// 15: 다른 조건 반영 건수 — 화염 선택 후 파멸 칩은 전체 2가 아니라 1이어야 함
W.setFilter("el", "fire");
assert.strictEqual(api.visibleRoster().length, 2);
const pathChips = els["filter-path"].chips;
const chipVal = (chips, attr, val) => chips.find((c) => c.attrs[attr] === val);
assert.strictEqual(chipVal(pathChips, "data-path", "destruction").nEl.textContent, "1",
  "파멸 칩 건수는 화염 조건 유지 시 1");
assert.strictEqual(chipVal(pathChips, "data-path", "all").nEl.textContent, "2",
  "전체 칩 건수는 다른 조건 유지 시 2");
assert.strictEqual(chipVal(els["filter-el"].chips, "data-el", "ice").nEl.textContent, "1",
  "얼음 칩 건수는 자기 축 교체 기준 1");
// 칩 DOM이 재생성되지 않아 초점 유지 가능해야 함
const focusedChip = chipVal(pathChips, "data-path", "destruction");
documentStub.activeElement = focusedChip;
W.setFilter("tier", "T0");
assert.strictEqual(els["filter-path"].chips.includes(focusedChip), true, "칩 DOM 재생성 금지(초점 보존)");
assert.strictEqual(documentStub.activeElement, focusedChip);

// 13: 0건 시 적용 조건 + 안내 + 복구 버튼 구분
W.onRosterSearch("없는이름");
assert.strictEqual(api.visibleRoster().length, 0);
assert.strictEqual(els["roster-empty"].hidden, false);
const conds = els["roster-empty-conds"].textContent;
for (const s of ['검색어 "없는이름"', "속성 화염", "티어 T0"])
  assert(conds.includes(s), "적용 조건에 포함: " + s + " / 실제: " + conds);
assert.strictEqual(els["roster-empty-clear"].hidden, false, "검색어 있으면 검색어만 지우기 노출");
assert.strictEqual(els["roster-empty-reset"].hidden, false, "필터 있으면 전체 초기화 노출");

// 14: 검색어만 지우기 — 필터 유지, 결과 복구, 초점은 검색 입력
documentStub.activeElement = els["roster-empty-clear"];
W.clearRosterSearch();
assert.strictEqual(api.state.q, "");
assert.strictEqual(api.state.el, "fire", "검색어만 지우기는 필터 유지");
assert.strictEqual(api.state.tier, "T0");
assert.strictEqual(api.visibleRoster().length, 2, "검색어 제거로 결과 복구");
assert.strictEqual(documentStub.activeElement, els["roster-q"], "초점 검색 입력으로");

// 14: 필터 전체 초기화 — 검색어+필터 모두 해제, 0건에서 눌러도 초점 소실 없음
W.onRosterSearch("없는이름");
assert.strictEqual(api.visibleRoster().length, 0);
documentStub.activeElement = els["roster-empty-reset"];
W.resetRoster();
assert.deepStrictEqual(
  [api.state.q, api.state.path, api.state.el, api.state.role, api.state.tier, api.state.rar],
  ["", "all", "all", "all", "all", "all"]);
assert.strictEqual(api.visibleRoster().length, 3, "전체 초기화로 결과 복구");
assert.strictEqual(els["roster-empty"].hidden, true);
assert(documentStub.activeElement && documentStub.activeElement !== els["roster-empty-reset"],
  "숨겨진 버튼에 초점이 남으면 안 됨");
assert.strictEqual(chipVal(els["filter-el"].chips, "data-el", "all").classList.contains("active"), true);
assert.strictEqual(chipVal(els["filter-el"].chips, "data-el", "fire").nEl.textContent, "2",
  "초기화 후 건수 전체 기준 복원");

console.log("PASS starrail roster filter (13/14/15)");
