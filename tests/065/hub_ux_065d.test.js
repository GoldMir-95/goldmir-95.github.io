/* 065-D 명조·원신·스타레일 퀵 액션 기능 테스트 (node tests/065/hub_ux_065d.test.js)
   허브 HTML에서 065-D JS 블록을 그대로 추출해 스텁 환경에서 실행한다. */
"use strict";
const fs = require("fs");
const path = require("path");
const ROOT = path.resolve(__dirname, "..", "..");
let passed = 0, failed = 0;
function check(name, cond) {
  if (cond) { passed++; console.log("PASS " + name); }
  else { failed++; console.log("FAIL " + name); }
}

const HUBS = [
  { slug: "wuwa", size: 3, tab: "tower" },
  { slug: "genshin", size: 4, tab: "reactions" },
  { slug: "starrail", size: 4, tab: "endgame" },
];

for (const hub of HUBS) {
  const html = fs.readFileSync(path.join(ROOT, "site/extra", hub.slug, "index.html"), "utf8");
  const start = html.indexOf("065-D 퀵 진입·카드 액션 */");
  const end = html.indexOf("function boot() {", start);
  check(hub.slug + " 065 block exists", start > 0 && end > start);
  const block = html.slice(html.indexOf("\n", start) + 1, end);

  // 스텁 환경
  const store = {};
  const toasts = [], copies = [];
  const els = {};
  const mkEl = () => ({
    textContent: "", classList: { toggle() {}, add() {}, remove() {} },
    setAttribute() {}, scrollIntoView() {}, focus() {},
  });
  const BY_ID = {};
  ["a", "b", "c", "d", "e"].forEach((id) => { BY_ID[id] = { id, ko: id.toUpperCase() }; });
  const env = {
    BY_ID,
    party: hub.size === 3 ? [null, null, null] : [],
    state: { ownedOnly: false },
    LS: {
      get: (k, d) => (k in store ? store[k] : d),
      set: (k, v) => { store[k] = v; return true; },
    },
    esc: (s) => String(s),
    showToast: (m) => toasts.push(m),
    copyText: (t, m) => copies.push([t, m]),
    saveParty: () => true,
    renderParty: () => {},
    renderRoster: () => {},
    switchTab: () => {},
    normalizeParty: (ids) => [ids[0] || null, ids[1] || null, ids[2] || null],
    CODES_ACTIVE: [{ code: "AAA" }, { code: "BBB" }],
    CODES_OK: [{ code: "CCC" }],
    // 252-B: 허브 3곳이 공용 SSOT 직접 렌더로 바뀌어 블록 밖의 분류기(스텁)를 주입한다.
    hubCodes252: () => ({ active: [{ code: "AAA" }, { code: "BBB" }], soft: [], dead: [] }),
    classifyCodes: () => ({ active: [{ code: "CCC" }], soft: [], dead: [] }),
    document: { getElementById: (id) => (els[id] = els[id] || mkEl()) },
    location: { origin: "https://example.test", pathname: "/" + hub.slug + "/",
                search: "?party=b,a,b,zzz", hash: "" },
    history: { replaced: "", replaceState(a, b, url) { this.replaced = url; } },
    window: {},
    setTimeout: (fn) => 0,
  };
  const names = Object.keys(env);
  const fn = new Function(...names, block + `
    return { togglePartyChar: window.togglePartyChar, toggleOwned: window.toggleOwned,
      toggleOwnedOnly: window.toggleOwnedOnly, copyAllCodes: window.copyAllCodes,
      copyPartyLink: window.copyPartyLink, initQuick065, cardActionsHtml,
      getParty: () => party, getOwned: () => ownedSet };`);
  const api = fn(...names.map((n) => env[n]));

  // ?party= 파라미터: 중복·미등록 제거, 탭 해시 설정
  api.initQuick065();
  const loaded = api.getParty().filter(Boolean);
  check(hub.slug + " party param dedupe/validate", loaded.join(",") === "b,a");
  check(hub.slug + " party param tab hash", env.history.replaced.endsWith("#tab-" + hub.tab));
  check(hub.slug + " quick code count", els["quick-code-count"].textContent ===
        String(hub.slug === "genshin" ? 1 : 2));

  // 카드에서 파티 토글: 빼기 → 넣기 → 가득 참
  api.togglePartyChar("b");
  check(hub.slug + " card party remove", !api.getParty().includes("b"));
  api.togglePartyChar("c"); api.togglePartyChar("d");
  if (hub.size === 4) api.togglePartyChar("e");
  check(hub.slug + " card party fill", api.getParty().filter(Boolean).length === hub.size);
  const before = api.getParty().filter(Boolean).join(",");
  api.togglePartyChar("b"); // 가득 참 → 변화 없음
  check(hub.slug + " card party full guard", api.getParty().filter(Boolean).join(",") === before);
  check(hub.slug + " card actions html", api.cardActionsHtml(BY_ID.a).includes("✓ 파티") &&
        api.cardActionsHtml(BY_ID.b).includes("+ 파티"));

  // 보유 표시 저장 + 보유만 토글
  api.toggleOwned("a"); api.toggleOwned("c"); api.toggleOwned("c");
  const ownedKey = Object.keys(store).find((k) => k.endsWith("_owned"));
  check(hub.slug + " owned saved", !!ownedKey && store[ownedKey].join(",") === "a");
  api.toggleOwnedOnly();
  check(hub.slug + " ownedOnly on", env.state.ownedOnly === true);

  // 코드 전부 복사 / 파티 링크 복사
  api.copyAllCodes();
  check(hub.slug + " copy all codes", copies[0][0] === (hub.slug === "genshin" ? "CCC" : "AAA\nBBB"));
  api.copyPartyLink();
  check(hub.slug + " copy party link", copies[1][0].startsWith("https://example.test/" + hub.slug + "/?party=") &&
        copies[1][0].endsWith("#tab-" + hub.tab));
}

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
