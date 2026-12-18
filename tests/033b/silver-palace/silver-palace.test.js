"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const html = fs.readFileSync(path.join(__dirname,"..","..","..","site","extra","silver-palace","index.html"), "utf8");

function extract(name) {
  const m = html.match(new RegExp("function " + name + "\\([^)]*\\) \\{[\\s\\S]*?\\n\\}\\n"));
  assert.ok(m, name + " 함수를 찾지 못함");
  return m[0];
}

let fixedNow = new Date(2026, 11, 18, 10, 0, 0).getTime();
class FixedDate extends Date {
  constructor(...args) { super(...(args.length ? args : [fixedNow])); }
  static now() { return fixedNow; }
}

function makeEl() {
  const classes = new Set();
  return {
    value: "", textContent: "", innerHTML: "",
    classList: {
      add: c => classes.add(c),
      remove: c => classes.delete(c),
      contains: c => classes.has(c),
    },
  };
}
const els = {
  "stamina-input": makeEl(),
  "stamina-result": makeEl(),
  "roman-output": makeEl(),
};
const ctx = vm.createContext({
  document: { getElementById: id => els[id] },
  Date: FixedDate,
  console,
});
vm.runInContext(extract("calcStamina") + "\n" + extract("decodeRoman"), ctx);

function stamina(value, now) {
  fixedNow = now.getTime();
  els["stamina-input"].value = String(value);
  els["stamina-result"].textContent = "";
  els["stamina-result"].innerHTML = "";
  ctx.calcStamina();
  return els["stamina-result"].innerHTML || els["stamina-result"].textContent;
}
function roman(str) {
  els["roman-output"].textContent = "";
  els["roman-output"].innerHTML = "";
  ctx.decodeRoman(str);
  return els["roman-output"].innerHTML || els["roman-output"].textContent;
}
const strip = s => s.replace(/<[^>]+>/g, "");

/* 07 활력 완충 날짜 표시 */
test("07 오늘 완충은 오늘 날짜와 함께 표시", () => {
  const out = strip(stamina(200, new Date(2026, 11, 18, 10, 0)));
  assert.match(out, /4시간 0분/);
  assert.match(out, /오늘\(12월 18일\) 14:00/);
});
test("07 자정을 넘기면 내일 날짜 표시", () => {
  const out = strip(stamina(230, new Date(2026, 11, 18, 23, 50)));
  assert.match(out, /내일\(12월 19일\) 00:50/);
});
test("07 월말을 넘기면 다음 달 날짜 표시", () => {
  const out = strip(stamina(230, new Date(2026, 0, 31, 23, 50)));
  assert.match(out, /내일\(2월 1일\) 00:50/);
});
test("07 연말을 넘기면 다음 해 1월 1일 표시", () => {
  const out = strip(stamina(239, new Date(2026, 11, 31, 23, 59)));
  assert.match(out, /내일\(1월 1일\) 00:05/);
});
test("07 정상식 유지: 0은 24시간, 240은 최대치", () => {
  assert.match(strip(stamina(0, new Date(2026, 11, 18, 10, 0))), /24시간 0분.*내일\(12월 19일\) 10:00/);
  assert.match(strip(stamina(240, new Date(2026, 11, 18, 10, 0))), /이미 최대치\(240\)/);
});

/* 08 입력 검증 */
for (const [label, value] of [["빈값", ""], ["소수 239.9", "239.9"], ["소수 0.1", "0.1"], ["범위밖 241", "241"], ["범위밖 -1", "-1"], ["문자", "abc"]]) {
  test("08 " + label + "은 허용 범위 안내, 부동소수점 잔여 없음", () => {
    const out = strip(stamina(value, new Date(2026, 11, 18, 10, 0)));
    assert.match(out, /0~240.*정수/);
    assert.doesNotMatch(out, /\d+\.\d+/);
    assert.doesNotMatch(out, /완충까지/);
  });
}

/* 09 로마 숫자 */
test("09 정상 변환 유지", () => {
  assert.match(strip(roman("IV-II-IX-VII")), /4 - 2 - 9 - 7/);
  assert.match(strip(roman("iv-ix")), /4 - 9/);
});
test("09 앞자리 0 유지", () => {
  assert.match(strip(roman("0-IV-IX-VII")), /0 - 4 - 9 - 7/);
});
test("09 잘못된 토큰은 자리를 밀지 않고 위치 안내", () => {
  const out = strip(roman("IV-A-IX"));
  assert.match(out, /4 - \? - 9/);
  assert.match(out, /2번째 'A'/);
});
test("09 비표준 로마 숫자 IC는 잘못된 위치 안내", () => {
  const out = strip(roman("IV-IC-IX"));
  assert.match(out, /4 - \? - 9/);
  assert.match(out, /2번째 'IC'/);
});
test("09 빈 자리도 위치 유지하며 안내", () => {
  const out = strip(roman("IV--IX"));
  assert.match(out, /4 - \? - 9/);
  assert.match(out, /2번째/);
});
test("09 빈 입력은 대시, HTML 주입 토큰은 이스케이프", () => {
  assert.equal(strip(roman("")), "변환 결과: -");
  const out = roman("IV-<b>-IX");
  assert.doesNotMatch(out, /<b>/);
  assert.match(strip(out), /2번째/);
});
