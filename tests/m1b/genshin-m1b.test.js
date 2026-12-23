'use strict';
/* M1-B 원신: 코드 첫 화면·분류, 공유 개인정보 제외, 지역/날짜 경계.
   실제 인라인 스크립트를 추출해 실행한다. 실행: node tests/m1b/genshin-m1b.test.js */
const fs = require('fs'), path = require('path'), assert = require('assert'), vm = require('vm');
const htmlPath = process.env.GENSHIN_HTML ||
  path.join(__dirname, '..', '..', 'site', 'extra', 'genshin', 'index.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const src = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map(m => m[1])
  .find(s => s.includes('원신 허브 스크립트'));
assert(src, 'app script not found');

function loadApp(seed) {
  const store = Object.assign({}, seed || {});
  const els = {};
  const mkEl = () => ({
    textContent: '', innerHTML: '', value: '', hidden: false, style: {},
    classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute() {}, getAttribute: () => null, addEventListener() {}, focus() {},
    querySelectorAll: () => [], closest: () => null, scrollIntoView() {},
  });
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
      addEventListener() {},
    },
    location: { hash: '', search: '', origin: 'https://example.test', pathname: '/genshin/' },
    history: { replaceState() {}, pushState() {}, back() {} },
    navigator: {},
    addEventListener() {},
  };
  sandbox.window = sandbox; sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(src, sandbox, { filename: 'genshin-inline.js' });
  return { api: sandbox.__nexaGenshin, store, els, sandbox };
}
const KST = s => new Date(s + '+09:00');
let n = 0;
function check(name, fn) { fn(); n++; console.log('ok', n, '-', name); }

/* 5) 첫 화면 */
check('codes 탭 진입은 히어로가 아닌 panel-codes로 스크롤', () => {
  assert.match(html, /name === "codes"[\s\S]{0,400}panel-codes[\s\S]{0,200}scrollIntoView/);
  assert.match(html, /#panel-codes \{ scroll-margin-top:/);
});
check('코드 행에 명시 복사 버튼과 aria-label', () => {
  const { api, els } = loadApp({});
  api.renderCodes(KST('2026-12-23T10:00:00'));
  assert.match(els['code-official'].innerHTML, /gi-code-copy">복사</);
  assert.match(els['code-official'].innerHTML, /aria-label="[A-Z0-9]+ 복사"/);
  assert.match(els['rail-codes'].innerHTML, /gi-code-copy">복사</);
});

/* 8) 분류 */
check('공식 확인과 만료 불명확 분리, 만료 확인 중은 활성에서 제외', () => {
  const { api } = loadApp({});
  const g = api.classifyCodes(KST('2026-12-23T10:00:00').getTime());
  const codes = a => a.map(c => c.code);
  assert.deepEqual(codes(g.official).sort(),
    ['AMONGSNEZHNAYA', 'BDDXLL2RKD9S', 'GENSHINGIFT', 'GS73XDGELU', 'GS73XOQOTQ'].sort());
  assert.ok(codes(g.confirmed).includes('ULBBS93Q1I7R'));
  assert.ok(codes(g.confirmed).includes('QYJWFB784MFL'));
  assert.deepEqual(codes(g.checking), ['CDOF4X83H7X2']);
  assert.ok(!codes(g.active).includes('CDOF4X83H7X2'));
  assert.equal(g.active.length, 11);
});
check('배지: 근거 없는 만료일 없이 불명확/미표기 명시', () => {
  const { api } = loadApp({});
  const at = KST('2026-12-23T10:00:00').getTime();
  const g = api.classifyCodes(at);
  const badge = code => api.codeBadge(g.active.concat(g.checking).find(c => c.code === code), at);
  assert.equal(badge('AMONGSNEZHNAYA'), '공식 확인 · 만료 미표기');
  assert.equal(badge('GENSHINGIFT'), '상시');
  assert.equal(badge('QYJWFB784MFL'), '확인 · 만료 불명확');
  assert.equal(badge('PJ2KEBRAYSRM'), '확인 · 2026-12-29 만료 표기 · 시각 미표기');
  assert.equal(badge('CDOF4X83H7X2'), '만료 확인 중');
});
check('만료 표기 경계 지나면 확정하지 않고 확인 중으로 강등', () => {
  const { api } = loadApp({});
  const before = api.classifyCodes(KST('2026-12-29T23:59:00').getTime());
  assert.ok(before.active.some(c => c.code === 'PJ2KEBRAYSRM'));
  const after = api.classifyCodes(KST('2026-12-30T00:00:00').getTime());
  assert.ok(after.checking.some(c => c.code === 'PJ2KEBRAYSRM'));
  assert.ok(!after.dead.some(c => c.code === 'PJ2KEBRAYSRM'));
  const ev = api.classifyCodes(KST('2027-01-16T01:00:00').getTime());
  assert.ok(ev.checking.some(c => c.code === 'TSARITSASCALLTOARMS'));
});
check('만료 목록에서 날짜 없는 항목은 만료일 미표기', () => {
  const { api, els } = loadApp({});
  api.renderCodes(KST('2026-12-23T10:00:00'));
  assert.match(els['code-expired'].innerHTML, /MIJIQ23V2437[\s\S]{0,200}만료일 미표기/);
  assert.doesNotMatch(els['code-expired'].innerHTML, /목록에서 사라짐 만료/);
});

/* 6) 공유 */
check('캐릭터 육성 공유 텍스트에 육성 결과만, 메모/보유 없음', () => {
  const { api, sandbox } = loadApp({ gi_memo: JSON.stringify('비밀메모'), gi_owned: JSON.stringify(['mavuika']) });
  // BY_ID 비공개라 shareChar 경로 대신 텍스트 빌더를 실제 캐릭터로 검증:
  const text = api.charShareText({
    id: 'x', ko: '테스트', tier: 'T0', el: 'pyro', role: 'dps', r: 5, wp: 'claymore',
    w: '무기', wa: ['대안'], set: '세트', tg: '목표', team: ['가', '나'],
  });
  assert.match(text, /추천 무기: 무기/);
  assert.match(text, /목표 스탯: 목표/);
  assert.doesNotMatch(text, /비밀메모|보유|UID/);
  assert.equal(typeof sandbox.shareChar, 'function');
  assert.match(html, /onclick="shareChar\(/);
  assert.match(html, /육성 결과 공유/);
});
check('파티 공유 텍스트: 조합+공명+반응, 개인정보 없음', () => {
  const { api, sandbox } = loadApp({ gi_memo: JSON.stringify('비밀메모') });
  const text = api.partyShareText(['mavuika', 'citlali', 'xilonen', 'bennett']);
  assert.match(text, /마비카/);
  assert.match(text, /원소 공명:/);
  assert.doesNotMatch(text, /비밀메모|보유|UID/);
  assert.equal(typeof sandbox.shareParty, 'function');
  assert.match(html, /onclick="shareParty\(\)">파티 결과 공유/);
  // 공유 URL은 id만: 소스에서 memo/owned를 읽지 않음
  const shareSrc = html.split('M1-B 공유')[1].split('window.copyPartyLink')[0];
  assert.doesNotMatch(shareSrc, /gi_memo|gi_owned|gi_routine|localStorage/);
});

/* 7) 지역/날짜 경계 */
check('Asia/Europe/America 서버 04:00 경계 전후 dayKey', () => {
  const { api } = loadApp({});
  const cases = [
    ['asia', '2027-01-01T04:59:59', '2026-12-31'], ['asia', '2027-01-01T05:00:00', '2027-01-01'],
    ['europe', '2027-01-01T11:59:59', '2026-12-31'], ['europe', '2027-01-01T12:00:00', '2027-01-01'],
    ['america', '2027-01-01T17:59:59', '2026-12-31'], ['america', '2027-01-01T18:00:00', '2027-01-01'],
  ];
  for (const [r, t, want] of cases) assert.equal(api.dayKey(KST(t), r), want, `${r} ${t}`);
});
check('서버 고정 오프셋: DST 전환일에도 리셋 KST 시각 불변', () => {
  const { api } = loadApp({});
  // 미국 DST 시작 2026-03-08, 유럽 2026-03-29 전후에도 게임 서버 고정 오프셋
  assert.equal(api.nextDaily(KST('2026-03-08T17:59:00'), 'america'), KST('2026-03-08T18:00:00').getTime());
  assert.equal(api.nextDaily(KST('2026-03-29T11:59:00'), 'europe'), KST('2026-03-29T12:00:00').getTime());
  assert.equal(api.nextDaily(KST('2026-11-01T17:59:00'), 'america'), KST('2026-11-01T18:00:00').getTime());
});
check('나선비경 16일 경계: halfMonthKey와 체크 해제', () => {
  const { api } = loadApp({ gi_routine: JSON.stringify({
    'm-abyss': true, 'm-theater': true,
    _win: { asia: { day: '2026-12-15', week: 'x', month: '2026-M12', half: '2026-M12-1' } },
  }) });
  assert.equal(api.halfMonthKey(KST('2026-12-16T04:59:00'), 'asia'), '2026-M12-1');
  assert.equal(api.halfMonthKey(KST('2026-12-16T05:00:00'), 'asia'), '2026-M12-16');
  assert.equal(api.halfMonthKey(KST('2026-12-16T17:59:00'), 'america'), '2026-M12-1');
  assert.equal(api.halfMonthKey(KST('2026-12-16T18:00:00'), 'america'), '2026-M12-16');
  const st = api.getRoutineState();
  st._win.asia.day = api.dayKey(KST('2026-12-16T05:00:00'), 'asia');
  st._win.asia.week = api.weekKey(KST('2026-12-16T05:00:00'), 'asia');
  api.syncRoutineWindows(KST('2026-12-16T05:00:00'));
  assert.equal(st['m-abyss'], undefined, '16일에 나선 체크 해제');
  assert.equal(st['m-theater'], true, '월간 항목은 유지');
});
check('nextAbyss 월/연 경계', () => {
  const { api } = loadApp({});
  assert.equal(api.nextAbyss(KST('2026-12-16T05:00:00'), 'asia'), KST('2027-01-01T05:00:00').getTime());
  assert.equal(api.nextAbyss(KST('2028-02-16T05:00:00'), 'asia'), KST('2028-03-01T05:00:00').getTime());
  assert.equal(api.nextWeekly(KST('2026-12-28T05:00:00'), 'asia'), KST('2027-01-04T05:00:00').getTime());
});
check('지역 전환 시 루틴 머리말 재렌더 코드 존재', () => {
  assert.match(html, /renderedRegion !== serverRegionKey\(\)/);
  assert.match(html, /e\.key === "gi_routine"[\s\S]{0,300}routineState = LS\.get\("gi_routine"/);
});

console.log(`\nPASS ${n} checks (${htmlPath})`);
