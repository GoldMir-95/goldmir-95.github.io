// ARC 플래너 저장 실패 처리 테스트
// index.html에서 실제 함수 원문(loadPlan/onPlan/resetPlan/applyBeginner 및 보조 함수)을 추출해
// 모의 localStorage·DOM 스텁으로 실행한다. 사용법: node test_plan_storage.js [index.html 경로]
'use strict';
const fs = require('fs');
const path = require('path');
const file = process.argv[2] || path.join(__dirname,'..','..','..','site','extra','arc-raiders','index.html');
const html = fs.readFileSync(file, 'utf8');

function extractFn(name) {
  const start = html.indexOf('function ' + name + '(');
  if (start < 0) return null;
  let i = html.indexOf('{', start), depth = 0;
  for (let j = i; j < html.length; j++) {
    if (html[j] === '{') depth++;
    else if (html[j] === '}') { depth--; if (depth === 0) return html.slice(start, j + 1); }
  }
  return null;
}
const fnNames = ['loadPlan', 'savePlan', 'showPlanStatus', 'onPlan', 'resetPlan', 'applyBeginner'];
const sources = fnNames.map(extractFn).filter(Boolean).join('\n');

let passed = 0, failed = 0;
function check(label, cond, detail) {
  if (cond) { passed++; console.log('PASS ' + label); }
  else { failed++; console.log('FAIL ' + label + (detail ? ' — ' + detail : '')); }
}

function makeEnv() {
  const store = new Map();
  const statusEl = { textContent: '' };
  const env = {
    store, statusEl, formSnapshot: null, tab: null, timers: [],
    failSet: false, failRemove: false,
  };
  env.localStorage = {
    getItem: (k) => (store.has(k) ? store.get(k) : null),
    setItem: (k, v) => { if (env.failSet) throw new Error('QuotaExceeded'); store.set(k, String(v)); },
    removeItem: (k) => { if (env.failRemove) throw new Error('SecurityError'); store.delete(k); },
  };
  const document = { getElementById: (id) => (id === 'plan-saved' ? statusEl : { value: '' }) };
  const sandbox = {
    localStorage: env.localStorage, document,
    setTimeout: (fn) => { env.timers.push(fn); return env.timers.length; },
    clearTimeout: () => {},
    renderPlanSum: () => {},
    setTab: (t) => { env.tab = t; },
  };
  // plan/PLAN_KEY/readForm/applyPlanToForm 스텁 + 실제 함수 원문
  const code = `
    var PLAN_KEY = 'nexa:arc:planner:v1';
    var plan = { aug:'loot1', shield:'light', w1:'Ferro', w2:'Stitcher', ammo:120, q:['a'], map:'Dam Battlegrounds' };
    var formEdit = null;
    function readForm() { if (formEdit) Object.assign(plan, formEdit); }
    function applyPlanToForm() { formSnapshot = JSON.parse(JSON.stringify(plan)); }
    var formSnapshot = null;
    var planStatusTimer = null;
    ${sources}
    return { get plan(){return plan;}, set plan(v){plan=v;},
       setFormEdit(v){formEdit=v;}, get formSnapshot(){return formSnapshot;},
       loadPlan, onPlan, resetPlan, applyBeginner };
  `;
  env.api = new Function('localStorage', 'document', 'setTimeout', 'clearTimeout', 'renderPlanSum', 'setTab', code)(
    sandbox.localStorage, sandbox.document, sandbox.setTimeout, sandbox.clearTimeout, sandbox.renderPlanSum, sandbox.setTab);
  // applyPlanToForm 스냅샷은 api.formSnapshot으로 읽는다
  env.snapshot = () => env.api.formSnapshot;
  return env;
}
const PREV = JSON.stringify({ aug: 'loot1', shield: 'light', w1: 'Anvil', w2: 'Stitcher', ammo: 60, q: ['x'], map: 'Dam Battlegrounds' });

// 1. 정상 저장
{
  const e = makeEnv(); e.store.set('nexa:arc:planner:v1', PREV);
  e.api.setFormEdit({ w1: 'Tempest' }); e.api.onPlan();
  check('정상 저장: 저장됨 표시', e.statusEl.textContent === '저장됨', JSON.stringify(e.statusEl.textContent));
  check('정상 저장: 저장소 갱신', JSON.parse(e.store.get('nexa:arc:planner:v1')).w1 === 'Tempest');
  e.timers.forEach((f) => f());
  check('정상 저장: 안내 자동 소멸', e.statusEl.textContent === '');
}
// 2. 쓰기 실패 + 재시도 + 재접속
{
  const e = makeEnv(); e.store.set('nexa:arc:planner:v1', PREV); e.failSet = true;
  e.api.setFormEdit({ w1: 'Tempest' }); e.api.onPlan();
  check('쓰기 실패: 저장됨으로 오안내 안 함', e.statusEl.textContent !== '저장됨' && e.statusEl.textContent.includes('저장하지 못'), JSON.stringify(e.statusEl.textContent));
  check('쓰기 실패: 편집 상태 유지', e.api.plan.w1 === 'Tempest');
  check('쓰기 실패: 이전 기록 보존', e.store.get('nexa:arc:planner:v1') === PREV);
  e.timers.forEach((f) => f());
  check('쓰기 실패: 안내가 사라지지 않음', e.statusEl.textContent.includes('저장하지 못'), JSON.stringify(e.statusEl.textContent));
  // 재접속 시 이전 기록으로 복원
  e.api.plan = { aug: 'loot1', shield: 'light', w1: 'Ferro', w2: 'Stitcher', ammo: 120, q: [], map: 'Dam Battlegrounds' };
  e.api.loadPlan();
  check('쓰기 실패 후 재접속: 이전 기록 복원', e.api.plan.w1 === 'Anvil', e.api.plan.w1);
  // 재시도 성공
  e.failSet = false; e.api.setFormEdit({ w1: 'Tempest' }); e.api.onPlan();
  check('재시도: 저장됨 표시', e.statusEl.textContent === '저장됨', JSON.stringify(e.statusEl.textContent));
  check('재시도: 저장소 갱신', JSON.parse(e.store.get('nexa:arc:planner:v1')).w1 === 'Tempest');
  e.api.plan = { aug: 'loot1', shield: 'light', w1: 'Ferro', w2: 'Stitcher', ammo: 120, q: [], map: 'Dam Battlegrounds' };
  e.api.loadPlan();
  check('재시도 후 재접속: 새 기록 복원', e.api.plan.w1 === 'Tempest', e.api.plan.w1);
}
// 3. 초기화 성공 / 삭제 실패 / 재시도
{
  const e = makeEnv(); e.store.set('nexa:arc:planner:v1', PREV);
  e.api.plan = JSON.parse(PREV); e.failRemove = true; e.api.resetPlan();
  check('삭제 실패: 완료 오안내 안 함', e.statusEl.textContent.includes('초기화하지 못'), JSON.stringify(e.statusEl.textContent));
  check('삭제 실패: 이전 기록 보존', e.store.get('nexa:arc:planner:v1') === PREV);
  check('삭제 실패: 화면 편집 상태 유지', e.api.plan.w1 === 'Anvil', e.api.plan.w1);
  e.failRemove = false; e.api.resetPlan();
  check('초기화 재시도: 기록 삭제', !e.store.has('nexa:arc:planner:v1'));
  check('초기화 재시도: 기본값 적용', e.api.plan.w1 === 'Ferro' && e.snapshot() && e.snapshot().w1 === 'Ferro');
  check('초기화 재시도: 완료 표시', e.statusEl.textContent.includes('초기화됨'), JSON.stringify(e.statusEl.textContent));
}
// 4. 초보 세팅 쓰기 실패 / 성공
{
  const e = makeEnv(); e.store.set('nexa:arc:planner:v1', PREV); e.failSet = true;
  e.api.plan = JSON.parse(PREV); e.api.applyBeginner(true);
  check('초보 세팅 쓰기 실패: 저장 완료 오안내 안 함', e.statusEl.textContent.includes('저장하지 못'), JSON.stringify(e.statusEl.textContent));
  check('초보 세팅 쓰기 실패: 이전 기록 보존', e.store.get('nexa:arc:planner:v1') === PREV);
  check('초보 세팅 쓰기 실패: 편집 상태(세팅) 유지', e.api.plan.w1 === 'Ferro' && e.snapshot() && e.snapshot().w1 === 'Ferro');
  check('초보 세팅: 플래너 탭 이동 유지', e.tab === 'planner');
  e.failSet = false; e.api.applyBeginner(false);
  check('초보 세팅 재시도: 저장됨 표시', e.statusEl.textContent === '저장됨', JSON.stringify(e.statusEl.textContent));
  check('초보 세팅 재시도: 저장소 갱신', JSON.parse(e.store.get('nexa:arc:planner:v1')).w1 === 'Ferro');
}

console.log(`\n결과: ${passed} 통과, ${failed} 실패 (${file})`);
process.exit(failed ? 1 : 0);
