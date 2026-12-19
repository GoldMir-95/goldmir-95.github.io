/* 036 분석 계측 안전화 테스트: GA4 ID 주입 시뮬레이션에서
   원본 검색어/제목/라벨이 외부 payload(gtag)에 절대 들어가지 않음을 검증.
   실행: node tests/036/analytics/test_analytics_safety.js [chrome.js 경로] */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const chromePath = process.argv[2] ||
  path.join(__dirname, "..", "..", "..", "site", "static", "js", "chrome.js");
const src = fs.readFileSync(chromePath, "utf8");

let pass = 0, fail = 0;
function ok(cond, name) {
  if (cond) { pass++; console.log("PASS " + name); }
  else { fail++; console.log("FAIL " + name); }
}

function runPage(withGtag) {
  const sent = [];
  const handlers = {};
  const store = {};
  const body = {
    getAttribute: (n) => ({ "data-page": "hub", "data-game": "genshin", "data-lang": "ko" })[n] || null,
    hasAttribute: () => true,
  };
  const document = {
    body,
    documentElement: { getAttribute: () => "ko" },
    referrer: "",
    querySelector: () => null,
    addEventListener: (type, fn) => { (handlers[type] = handlers[type] || []).push(fn); },
  };
  const window = {
    localStorage: {
      getItem: (k) => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
      removeItem: (k) => { delete store[k]; },
    },
    navigator: {},
    setTimeout, clearTimeout,
  };
  if (withGtag) window.gtag = (...args) => sent.push(args);
  const sandbox = {
    window, document, console, setTimeout, clearTimeout,
    location: { pathname: "/ko/genshin/", hash: "", host: "example.test" },
    navigator: {},
  };
  sandbox.window.window = sandbox.window;
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox);
  return { sent, handlers, window, store };
}

const SECRET_Q = "비밀검색어xyz";
const SECRET_TITLE = "비밀제목abc";
const SECRET_LABEL = "비밀라벨def";

// 1) gtag 없음(ID 미설정) → 외부 전송 0
{
  const { sent, window } = runPage(false);
  window.NEXA_TRACK("search", { q: SECRET_Q, results: 3, lang: "ko" });
  ok(sent.length === 0, "ID 없으면 외부 전송 0");
}

// 2) gtag 주입 시뮬레이션 → 원본 문자열 payload에 없음
{
  const { sent, window } = runPage(true);
  window.NEXA_TRACK("search", { q: SECRET_Q, results: 3, lang: "ko" });
  window.NEXA_TRACK("search_select", { title: SECRET_TITLE, q: SECRET_Q, href: "/ko/genshin/?q=" + SECRET_Q, lang: "ko" });
  window.NEXA_TRACK("select_item", { item: "/ko/x/?token=" + SECRET_LABEL, label: SECRET_LABEL, href: "/ko/x/?token=" + SECRET_LABEL, lang: "ko" });
  window.NEXA_TRACK("custom_event", { memo: SECRET_Q, slug: "genshin" });
  const payload = JSON.stringify(sent);
  ok(!payload.includes(SECRET_Q), "원본 검색어 q 미전송");
  ok(!payload.includes(SECRET_TITLE), "원본 title 미전송");
  ok(!payload.includes(SECRET_LABEL), "원본 label/item 쿼리 미전송");
  const searchEv = sent.find((a) => a[1] === "search");
  ok(!!searchEv && searchEv[2].results === 3 && searchEv[2].lang === "ko", "안전 필드(results/lang) 유지");
  ok(!!searchEv && ("q_len" in searchEv[2] || "has_q" in searchEv[2]), "q는 길이/존재 버킷으로만 전송");
  const pv = sent.filter((a) => a[1] === "page_view");
  ok(pv.length === 1, "page_view 1회만 전송 (이중 집계 없음)");
}

// 3) 완료 행동 이벤트(tool_complete) 존재 + 안전
{
  const { sent, window } = runPage(true);
  ok(typeof window.NEXA_ANALYTICS.trackComplete === "function", "trackComplete 훅 존재");
  if (window.NEXA_ANALYTICS.trackComplete) {
    window.NEXA_ANALYTICS.trackComplete("coupon-copy", "copy");
    const ev = sent.find((a) => a[1] === "tool_complete");
    ok(!!ev && ev[2].tool === "coupon-copy" && ev[2].action === "copy", "tool_complete 전송(안전 필드)");
  }
}

// 4) build.py gtag config에 send_page_view:false
{
  const buildPy = fs.readFileSync(path.join(path.dirname(chromePath), "..", "..", "..", "scripts", "build.py"), "utf8");
  ok(buildPy.includes("send_page_view"), "build.py send_page_view 설정 존재");
  ok(/send_page_view\W{0,4}false/.test(buildPy), "build.py send_page_view:false");
}

console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
