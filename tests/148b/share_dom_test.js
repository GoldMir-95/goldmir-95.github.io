/* 148-B: 가짜 DOM으로 ?s= 복원(입력·체크박스·TFT 픽·인벤토리) 후 재직렬화까지 실행 */
const fs = require("fs"), vm = require("vm"), assert = require("assert");
function el(tag, attrs) {
  const e = { tagName: tag.toUpperCase(), attributes: [], _attrs: attrs || {},
    children: [], listeners: {}, textContent: "", className: "", style: {},
    classList: { _s: new Set(), add(c){this._s.add(c);}, remove(c){this._s.delete(c);} } };
  Object.keys(e._attrs).forEach(k => e.attributes.push({ name: k, value: e._attrs[k] }));
  e.getAttribute = k => (k in e._attrs ? e._attrs[k] : null);
  e.setAttribute = (k, v) => { e._attrs[k] = v; };
  e.addEventListener = (ev, fn) => { (e.listeners[ev] = e.listeners[ev] || []).push(fn); };
  e.dispatchEvent = ev => { e._lastEvent = ev.type; return true; };
  e.click = () => { e._clicks = (e._clicks || 0) + 1; if (e._onClick) e._onClick(); };
  e.appendChild = c => { e.children.push(c); c.parentNode = e; return c; };
  e.insertBefore = c => e.appendChild(c);
  e.querySelector = () => null;
  e.remove = () => {};
  return e;
}
const em = el("input", { "data-tc-em": "", type: "number" });
em.id = ""; em.value = "10"; em.defaultValue = "10";
const boss = el("input", { "data-tc-maple-boss": "", type: "checkbox" });
boss.id = ""; boss.value = "3"; boss.checked = true; boss.defaultChecked = true;
const pick = el("button", { "data-tc-tft-side": "a", "data-key": "sword", "aria-pressed": "false" });
pick._onClick = () => pick.setAttribute("aria-pressed", "true");
const invOut = el("output", { "data-tc-inv-count": "bow" }); invOut.textContent = "0";
const invInc = el("button", { "data-tc-inv-inc": "bow" });
invInc._onClick = () => { invOut.textContent = String(+invOut.textContent + 1); };
const result = el("div", {}); result.parentNode = el("div", {});
const root = el("section", {});
root.querySelectorAll = sel => {
  if (sel === "input,select,textarea") return [em, boss];
  if (sel === "[data-tc-tft-side]") return [pick];
  if (sel === "[data-tc-inv-count]") return [invOut];
  if (sel === '[data-tc-tft-side="a"]') return [pick];
  if (sel === '[data-tc-tft-side="b"]') return [];
  if (sel === '[data-tc-inv-inc="bow"]') return [invInc];
  return [];
};
root.querySelector = sel => sel === ".tc-result" ? result
  : sel === '[data-tc-inv-inc="bow"]' ? invInc : null;
const body = el("body", {});
let replaced = "";
const sandbox = {
  console, setTimeout, clearTimeout, URLSearchParams, Promise,
  Event: class { constructor(type) { this.type = type; } },
  location: { search: "?s=em.55~maple-boss-3.0~tft-a.sword~inv-bow.3",
              pathname: "/ko/tools/x/", hash: "", href: "https://example.test/ko/tools/x/?s=..." },
  history: { replaceState: (a, b, url) => { replaced = url; } },
  navigator: {},
  document: { readyState: "complete", body,
    querySelectorAll: sel => sel === "[data-tool-content]" ? [root] : [],
    querySelector: () => null,
    createElement: tag => el(tag, {}) },
};
sandbox.window = sandbox;
vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), sandbox);
assert.strictEqual(em.value, "55", "입력 복원");
assert.strictEqual(boss.checked, false, "기본 체크 해제 복원");
assert.strictEqual(pick._clicks, 1, "TFT 픽 복원 클릭");
assert.strictEqual(invOut.textContent, "3", "인벤토리 복원");
assert.ok(body.children.some(c => c.className === "tc-toast148" &&
  /복원/.test(c.textContent)), "복원 토스트");
/* 사용자 변경 후 클릭 위임 동기화 → URL 재직렬화 */
em.value = "77";
root.listeners.click.forEach(fn => fn());
setTimeout(() => {
  assert.ok(replaced.includes("em.77"), "재직렬화 em: " + replaced);
  assert.ok(replaced.includes("tft-a.sword"), "재직렬화 tft: " + replaced);
  assert.ok(replaced.includes("inv-bow.3"), "재직렬화 inv: " + replaced);
  assert.ok(replaced.includes("maple-boss-3.0"), "재직렬화 boss: " + replaced);
  console.log("share dom ok:", replaced);
}, 320);
