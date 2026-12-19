'use strict';
/* 원신 허브 실제 스크립트를 추출해 실행하는 테스트 (복사 로직 아님).
   실행: node tests/genshin-reset.test.js  (repo 레이아웃에서도 경로 자동 탐색) */
const fs = require('fs'), path = require('path'), assert = require('assert'), vm = require('vm');

function findHtml() {
  const cands = [
    process.env.GENSHIN_HTML,
    path.join(__dirname, '..', 'index.html'),
    path.join(__dirname, '..', '..', '..', 'site', 'extra', 'genshin', 'index.html'),
  ].filter(Boolean);
  for (const c of cands) if (fs.existsSync(c)) return c;
  throw new Error('genshin index.html not found: ' + cands.join(', '));
}
const htmlPath = findHtml();
const html = fs.readFileSync(htmlPath, 'utf8');

function appScript() {
  const blocks = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1]);
  const src = blocks.find(s => s.includes('원신 허브 스크립트'));
  assert(src, 'app script block not found');
  return src;
}

/* localStorage 스텁 + 최소 DOM 스텁으로 실제 앱 스크립트를 새 컨텍스트에서 실행.
   document.readyState='loading'이라 boot()는 실행되지 않고, 노출된 실제 함수만 검증한다. */
function loadApp(storageSeed) {
  const store = Object.assign({}, storageSeed || {});
  const els = {};
  const mkEl = () => ({
    textContent: '', innerHTML: '', value: '', hidden: false, style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {}, getAttribute: () => null, addEventListener() {}, focus() {},
    querySelectorAll: () => [], closest: () => null,
  });
  const listeners = {};
  const sandbox = {
    console, setInterval: () => 0, clearInterval() {}, setTimeout, clearTimeout,
    localStorage: {
      getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = String(v); },
      removeItem: k => { delete store[k]; },
    },
    document: {
      readyState: 'loading', hidden: false,
      documentElement: mkEl(), body: mkEl(),
      getElementById: id => (els[id] = els[id] || mkEl()),
      querySelectorAll: () => [], createElement: () => mkEl(),
      addEventListener: (t, f) => { (listeners[t] = listeners[t] || []).push(f); },
    },
    location: { hash: '' },
    addEventListener: (t, f) => { (listeners[t] = listeners[t] || []).push(f); },
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(appScript(), sandbox, { filename: 'genshin-inline.js' });
  return { api: sandbox.__nexaGenshin, store, els, listeners, sandbox };
}

const KST = s => new Date(s + '+09:00');
let n = 0;
function check(name, fn) { fn(); n++; console.log('ok', n, '-', name); }

/* ---------- (a) 현재 버전 표기 ---------- */
check('title/meta/og가 현재 7.3을 표기하고 7.2를 현재처럼 쓰지 않음', () => {
  assert.match(html, /<title>[^<]*7\.3/);
  assert.doesNotMatch(html, /<title>[^<]*7\.2 캐릭터/);
  assert.match(html, /name="description" content="[^"]*7\.3 「그녀가 사랑한 세상」/);
  assert.match(html, /property="og:title" content="[^"]*7\.3/);
  assert.match(html, /property="og:description" content="[^"]*현재 7\.3/);
});
check('chip/eyebrow/KPI가 현재 7.3, 티어 수치는 7.2 기준으로 분리 표기', () => {
  assert.match(html, /VER 7\.3 현재/);
  assert.match(html, /gi-eyebrow">Ver 7\.3 · 그녀가 사랑한 세상/);
  assert.match(html, /<div class="gi-kpi"><b>7\.3<\/b><span>현재 버전<\/span>/);
  assert.match(html, /id="roster-sub">티어 7\.2 기준/);
  assert.match(html, /티어 기준<\/strong> — Prydwen의 7\.2/);
  assert.doesNotMatch(html, /VER 7\.2 기준/);
  assert.doesNotMatch(html, /Ver 7\.2 · 종말의 서막/);
});
check('FAQ/JSON-LD가 7.3 적용 완료(2026-12-16)를 현재 상태로 설명', () => {
  assert.match(html, /현재 버전은 7\.3 「그녀가 사랑한 세상」/);
  assert.match(html, /2026년 12월 16일 07시\(한국 시간\) 점검/);
  assert.doesNotMatch(html, /2026년 12월 15일 기준 7\.2 버전/);
});

/* ---------- (b) 지역별 리셋 ---------- */
check('실제 앱 함수가 노출됨', () => {
  const { api } = loadApp({});
  assert(api, '__nexaGenshin 없음');
  for (const f of ['serverRegionKey', 'resetHourKST', 'dayKey', 'weekKey', 'monthKey',
                   'nextDaily', 'nextWeekly', 'nextAbyss', 'syncRoutineWindows', 'tickClocks'])
    assert.equal(typeof api[f], 'function', f);
});
check('MY 저장 지역(nexa:my:tasks:v1.region)을 읽고, 없거나 잘못되면 아시아 기본', () => {
  assert.equal(loadApp({}).api.serverRegionKey(), 'asia');
  assert.equal(loadApp({ 'nexa:my:tasks:v1': JSON.stringify({ region: 'europe' }) }).api.serverRegionKey(), 'europe');
  assert.equal(loadApp({ 'nexa:my:tasks:v1': JSON.stringify({ region: 'america' }) }).api.serverRegionKey(), 'america');
  assert.equal(loadApp({ 'nexa:my:tasks:v1': JSON.stringify({ region: 'mars' }) }).api.serverRegionKey(), 'asia');
  assert.equal(loadApp({ 'nexa:my:tasks:v1': '{broken' }).api.serverRegionKey(), 'asia');
});
check('지역별 리셋 KST 시각: 아시아 05, 유럽 12, 아메리카 18', () => {
  const { api } = loadApp({});
  assert.equal(api.resetHourKST('asia'), 5);
  assert.equal(api.resetHourKST('europe'), 12);
  assert.equal(api.resetHourKST('america'), 18);
});
check('nextDaily 고정 시각: 리셋 직전/정각 경계(정각=새 기간, 다음은 +24h)', () => {
  const { api } = loadApp({});
  const cases = [
    ['asia', '2026-12-19T04:59:00', '2026-12-19T05:00:00'],
    ['asia', '2026-12-19T05:00:00', '2026-12-20T05:00:00'],
    ['europe', '2026-12-19T11:59:00', '2026-12-19T12:00:00'],
    ['europe', '2026-12-19T12:00:00', '2026-12-20T12:00:00'],
    ['america', '2026-12-19T17:59:00', '2026-12-19T18:00:00'],
    ['america', '2026-12-19T18:00:00', '2026-12-20T18:00:00'],
  ];
  for (const [region, now, want] of cases)
    assert.equal(api.nextDaily(KST(now), region), KST(want).getTime(), `${region} ${now}`);
});
check('dayKey 경계: 리셋 정각부터 새 날짜 키', () => {
  const { api } = loadApp({});
  assert.equal(api.dayKey(KST('2026-12-19T04:59:00'), 'asia'), '2026-12-18');
  assert.equal(api.dayKey(KST('2026-12-19T05:00:00'), 'asia'), '2026-12-19');
  assert.equal(api.dayKey(KST('2026-12-19T11:59:00'), 'europe'), '2026-12-18');
  assert.equal(api.dayKey(KST('2026-12-19T12:00:00'), 'europe'), '2026-12-19');
  assert.equal(api.dayKey(KST('2026-12-19T17:59:00'), 'america'), '2026-12-18');
  assert.equal(api.dayKey(KST('2026-12-19T18:00:00'), 'america'), '2026-12-19');
});
check('weekKey/monthKey도 지역 리셋 경계를 따름 (2026-12-21 월요일, 2027-01-01)', () => {
  const { api } = loadApp({});
  assert.notEqual(api.weekKey(KST('2026-12-21T04:59:00'), 'asia'),
                  api.weekKey(KST('2026-12-21T05:00:00'), 'asia'));
  assert.equal(api.weekKey(KST('2026-12-21T11:59:00'), 'europe'),
               api.weekKey(KST('2026-12-20T12:00:00'), 'europe'));
  assert.notEqual(api.monthKey(KST('2027-01-01T04:59:00'), 'asia'),
                  api.monthKey(KST('2027-01-01T05:00:00'), 'asia'));
  assert.equal(api.monthKey(KST('2027-01-01T17:59:00'), 'america'), '2026-M12');
  assert.equal(api.monthKey(KST('2027-01-01T18:00:00'), 'america'), '2027-M1');
});
check('nextWeekly/nextAbyss도 지역 시각 사용', () => {
  const { api } = loadApp({});
  // 2026-12-19 토요일 → 다음 월요일 2026-12-21 유럽 12:00 KST
  assert.equal(api.nextWeekly(KST('2026-12-19T13:00:00'), 'europe'), KST('2026-12-21T12:00:00').getTime());
  assert.equal(api.nextWeekly(KST('2026-12-21T12:00:00'), 'europe'), KST('2026-12-28T12:00:00').getTime());
  // 나선비경 16일 아메리카 18:00 KST
  assert.equal(api.nextAbyss(KST('2026-12-15T19:00:00'), 'america'), KST('2026-12-16T18:00:00').getTime());
  assert.equal(api.nextAbyss(KST('2026-12-16T18:00:00'), 'america'), KST('2027-01-01T18:00:00').getTime());
});

/* ---------- (c) 열어둔 채 롤오버 ---------- */
check('syncRoutineWindows: 리셋 통과 시 일일 체크만 풀리고 주간/월간 유지', () => {
  const seed = { gi_routine: JSON.stringify({
    'd-comm': true, 'w-boss': true, 'm-abyss': true,
    _win: { asia: { day: '2026-12-18', week: null, month: null } },
  }) };
  const { api, store } = loadApp(seed);
  // 주간/월간 키를 현재 값으로 맞춰 둔 뒤 일일 경계만 넘긴다
  const st = api.getRoutineState();
  st._win.asia.week = api.weekKey(KST('2026-12-19T05:00:00'), 'asia');
  st._win.asia.month = api.monthKey(KST('2026-12-19T05:00:00'), 'asia');
  const changed = api.syncRoutineWindows(KST('2026-12-19T05:00:00'));
  assert.equal(changed, true);
  assert.equal(st['d-comm'], undefined);
  assert.equal(st['w-boss'], true);
  assert.equal(st['m-abyss'], true);
  assert.equal(st._win.asia.day, '2026-12-19');
  assert.equal(JSON.parse(store.gi_routine)._win.asia.day, '2026-12-19');
  // 같은 기간 재호출은 멱등
  assert.equal(api.syncRoutineWindows(KST('2026-12-19T06:00:00')), false);
});
check('tickClocks가 롤오버를 수행하고 카운트다운을 지역 기준으로 갱신', () => {
  const seed = {
    'nexa:my:tasks:v1': JSON.stringify({ region: 'europe' }),
    gi_routine: JSON.stringify({ 'd-comm': true, _win: { europe: { day: '2026-12-18', week: 'x', month: 'x' } } }),
  };
  const { api, els } = loadApp(seed);
  const st = api.getRoutineState();
  st._win.europe.week = api.weekKey(KST('2026-12-19T12:00:00'), 'europe');
  st._win.europe.month = api.monthKey(KST('2026-12-19T12:00:00'), 'europe');
  api.tickClocks(KST('2026-12-19T11:59:59'));
  assert.equal(st['d-comm'], true, '리셋 전에는 체크 유지');
  assert.equal(els['cd-daily'].textContent, '00:00:01');
  api.tickClocks(KST('2026-12-19T12:00:00'));
  assert.equal(st['d-comm'], undefined, '정각에 새 기간으로 롤오버');
  assert.equal(els['cd-daily'].textContent, '1일 00:00:00');
});
check('지역 전환 시 다른 지역 창 기록을 덮지 않음 (왕복 보호)', () => {
  const seed = { gi_routine: JSON.stringify({
    'd-comm': true,
    _win: { asia: { day: '2026-12-19', week: 'w', month: 'm' } },
  }) };
  const { api } = loadApp(Object.assign(
    { 'nexa:my:tasks:v1': JSON.stringify({ region: 'europe' }) }, seed));
  const st = api.getRoutineState();
  st._win.asia.week = api.weekKey(KST('2026-12-19T13:00:00'), 'asia');
  st._win.asia.month = api.monthKey(KST('2026-12-19T13:00:00'), 'asia');
  api.syncRoutineWindows(KST('2026-12-19T13:00:00'));
  assert.equal(st._win.asia.day, '2026-12-19', '아시아 창 기록 보존');
  assert.equal(st._win.europe.day, '2026-12-19');
  assert.equal(st['d-comm'], true, '첫 유럽 방문에서 체크를 지우지 않음');
});
check('visibilitychange/pageshow/storage 재계산 리스너 등록 코드 존재', () => {
  assert.match(html, /visibilitychange/);
  assert.match(html, /pageshow/);
  assert.match(html, /addEventListener\("storage"/);
});
check('리셋 라벨에 지역 표기 요소 존재 (기본 아시아 명시)', () => {
  assert.match(html, /id="routine-reset-label">아시아 서버 · KST 05:00 초기화/);
  assert.match(html, /id="cd-daily-label"/);
  assert.match(html, /id="cd-weekly-label"/);
  assert.match(html, /id="cd-abyss-label"/);
});

console.log(`\nPASS ${n} checks (${htmlPath})`);
