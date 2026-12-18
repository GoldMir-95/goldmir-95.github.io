import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';

const html = fs.readFileSync(new URL('../../../site/extra/pokemon/index.html', import.meta.url), 'utf8');
const dataJson = html.match(/id="pkm-data"[^>]*>([\s\S]*?)<\/script>/)[1];
const script = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]).at(-1);

function load() {
  const els = new Map();
  const makeEl = id => ({
    id, innerHTML: '', textContent: id === 'pkm-data' ? dataJson : '', hidden: false,
    options: [], value: '', dataset: {}, style: {}, attrs: {},
    setAttribute(k, v) { this.attrs[k] = v; }, getAttribute(k) { return this.attrs[k] ?? null; },
    removeAttribute(k) { delete this.attrs[k]; }, focus() {},
  });
  const document = {
    documentElement: { dataset: {} },
    getElementById(id) { if (!els.has(id)) els.set(id, makeEl(id)); return els.get(id); },
    querySelectorAll() { return []; },
  };
  const ctx = vm.createContext({
    document, console, history: { replaceState() {} }, location: { hash: '' },
    localStorage: { getItem: () => null, setItem() {} },
    window: { addEventListener() {} },
    NXS: { portrait: o => `<svg data-name="${o.name}"></svg>` },
  });
  vm.runInContext(script, ctx);
  return { ctx, els, run: code => vm.runInContext(code, ctx) };
}

let passed = 0;
function check(name, fn) { fn(); passed++; console.log('ok -', name); }

// 16: 싱글 전용 선택 후 더블 전환 -> 잔존 제거, 더블 첫 항목으로 교체
check('16 single-only selection removed on switch to double', () => {
  const { run, els } = load();
  run(`selectMon('golisopod'); setMode('double')`);
  assert.equal(run(`state.sel`), 'rillaboom');
  assert.ok(!els.get('detail').innerHTML.includes('갑주무사'));
  assert.ok(els.get('detail').innerHTML.includes('고릴타'));
  assert.ok(!els.get('quick-weak').innerHTML.includes('갑주무사'));
});

// 16: 더블 전용 선택 후 싱글 전환 -> 잔존 제거
check('16 double-only selection removed on switch to single', () => {
  const { run, els } = load();
  run(`setMode('double'); selectMon('whimsicott'); setMode('single')`);
  assert.equal(run(`state.sel`), 'primarina');
  assert.ok(!els.get('detail').innerHTML.includes('엘풍'));
});

// 16: 양쪽 유효 선택은 유지
check('16 valid selection preserved both directions', () => {
  const { run } = load();
  run(`selectMon('primarina'); setMode('double')`);
  assert.equal(run(`state.sel`), 'primarina');
  run(`setMode('single')`);
  assert.equal(run(`state.sel`), 'primarina');
});

// 17: 상세는 현재 형식 순위·근거·출처만, 근거 없으면 미제공
check('17 detail shows current-format rank evidence with source', () => {
  const { run, els } = load();
  run(`selectMon('primarina')`);
  let d = els.get('detail').innerHTML;
  assert.ok(d.includes('공식 1위') && d.includes('Champions Helper'), d);
  assert.ok(!d.includes('토너먼트'), 'single detail must not show double evidence');
  run(`setMode('double')`);
  d = els.get('detail').innerHTML;
  assert.ok(d.includes('커뮤니티 5위') && d.includes('poch.ms'), d);
  assert.ok(d.includes('토너먼트 24%') && d.includes('victorpoke'), d);
  assert.ok(!d.includes('공식 1위'), 'double detail must not show single rank');
});

// 17: 더블 근거 없는 항목은 싱글 값으로 채우지 않고 미제공 (리자몽: dr/dp/dit/dmv 없음, tp만 있음)
check('17 missing double evidence is 미제공, not single fallback', () => {
  const { run, els } = load();
  run(`setMode('double'); selectMon('charizard')`);
  const d = els.get('detail').innerHTML;
  assert.ok(d.includes('미제공'), d);
  assert.ok(!d.includes('솔라빔'), 'single moves must not leak into double detail');
  assert.ok(!d.includes('맹화'), 'single ability must not leak into double detail');
  assert.ok(d.includes('토너먼트 14.3%'), d);
});

// 17: 반올림 동률이어도 원본 순위(dr) 유지 — 히드런 27% 3위, 엘풍 27% 2위
check('17 rounded ties keep original rank', () => {
  const { run, els } = load();
  run(`setMode('double')`);
  const bars = els.get('comm-bars').innerHTML;
  const rankOf = name => {
    const m = bars.match(new RegExp(`<span class="rank">(\\d+)</span>\\s*<span class="nm2">${name}</span>`));
    return m && Number(m[1]);
  };
  assert.equal(rankOf('엘풍'), 2);
  assert.equal(rankOf('히드런'), 3);
  assert.equal(rankOf('한카리아스'), 8); // 16% 동률, 원본 8위
  assert.equal(rankOf('레지에레키'), 9); // 16% 동률, 원본 9위
  // 순위 행도 원본 dr 사용, dr 없는 찌르호크·리자몽은 순위 미제공(—)
  const rows = els.get('rank-rows').innerHTML;
  assert.ok(!/<span class="rk">10<\/span>[\s\S]{0,200}찌르호크/.test(rows), rows);
});

// 18: 커스텀 타입(공통 유효 입력)은 형식 전환 양방향 보존, 전용 선택만 분리
check('18 custom calculator types preserved both directions', () => {
  const { run } = load();
  run(`selectMon('golisopod'); setType(1,'불꽃'); setType(2,'페어리'); setMode('double')`);
  assert.equal(run(`state.t1`), '불꽃');
  assert.equal(run(`state.t2`), '페어리');
  assert.equal(run(`state.custom`), true);
  assert.equal(run(`state.sel`), 'rillaboom'); // 전용 선택은 분리
  run(`selectMon('whimsicott'); setType(1,'강철'); setType(2,'없음'); setMode('single')`);
  assert.equal(run(`state.t1`), '강철');
  assert.equal(run(`state.t2`), '없음');
  assert.equal(run(`state.custom`), true);
  assert.equal(run(`state.sel`), 'primarina');
});

// 18: 커스텀이 아니면 계산기는 새 형식 선택의 타입을 따름
check('18 non-custom calculator follows new selection', () => {
  const { run } = load();
  run(`selectMon('golisopod'); setMode('double')`);
  assert.equal(run(`state.t1`), '풀'); // 고릴타
  assert.equal(run(`state.custom`), false);
  run(`selectMon('whimsicott'); setMode('single')`);
  assert.equal(run(`state.t1`), '물'); // 누리레느
  assert.equal(run(`state.t2`), '페어리');
});

// 18: 유효 선택 + 커스텀 입력은 전환해도 둘 다 보존
check('18 valid selection and custom types both preserved', () => {
  const { run } = load();
  run(`selectMon('primarina'); setType(1,'드래곤'); setType(2,'없음'); setMode('double')`);
  assert.equal(run(`state.sel`), 'primarina');
  assert.equal(run(`state.t1`), '드래곤');
  run(`setMode('single')`);
  assert.equal(run(`state.sel`), 'primarina');
  assert.equal(run(`state.t1`), '드래곤');
});

console.log(`\n${passed} passed`);
