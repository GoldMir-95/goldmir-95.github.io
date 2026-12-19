// 명조 파티 빌더 빈 슬롯 회귀 테스트 (034-B)
// 실제 site/extra/wuwa/index.html 의 함수(normalizeParty/filledMembers/renderParty/
// openPicker/pickChar/removeSlot/clearParty/copyParty)를 그대로 추출해 실행한다.
// 실행: node tests/034b/wuwa/wuwa-party.test.js  (repo 루트 기준)
//       로컬 복사본에서는 WUWA_HTML 환경변수로 경로 지정 가능
const fs = require('fs');
const path = require('path');
const htmlPath = process.env.WUWA_HTML ||
  path.join(__dirname, '../../../site/extra/wuwa/index.html');
const src = fs.readFileSync(htmlPath, 'utf8');

function slice(startMarker, endMarker) {
  const a = src.indexOf(startMarker);
  const b = src.indexOf(endMarker, a);
  if (a < 0 || b < 0) throw new Error('slice not found: ' + startMarker);
  return src.slice(a, b);
}
const code = [
  slice('  var EL = {', '  var CODES_ACTIVE'),
  slice('  var LS = {', '  var CHOSEONG'),
  slice('  function norm(', '  function matches('),
  slice('  function esc(s) {', '  function matches('),
  slice('  function matches(c, q) {', '  function elSvg('),
  slice('  function showToast(msg) {', '  function legacyCopy('),
  slice('  function normalizeParty(raw) {', '  /* --------------------------------------------------------------- 루틴 */'),
].join('\n');

function boot(saved) {
  const els = {};
  const mkEl = id => els[id] || (els[id] = {
    id, innerHTML: '', textContent: '', hidden: false, value: '',
    focus() {}, classList: { add() {}, remove() {} },
  });
  const store = {};
  if (saved !== undefined) store['wu_party'] = JSON.stringify(saved);
  const sandbox = {
    document: { getElementById: mkEl, body: { style: {} } },
    localStorage: {
      getItem: k => (k in store ? store[k] : null),
      setItem: (k, v) => { store[k] = v; },
      removeItem: k => { delete store[k]; },
    },
    NXS: { portrait: o => '<img alt="' + o.name + '">' },
    navigator: {},
    setTimeout, clearTimeout,
  };
  sandbox.window = sandbox;
  sandbox.globalThis = sandbox;
  const vm = require('vm');
  vm.createContext(sandbox);
  vm.runInContext(code +
    '\n;globalThis.__api={getParty:function(){return party;},renderParty:renderParty,' +
    'normalizeParty:normalizeParty,filledMembers:filledMembers};', sandbox);
  sandbox.__api.renderParty();
  return { api: sandbox.__api, win: sandbox, els, store };
}

let pass = 0, fail = 0;
function check(name, cond, extra) {
  if (cond) { pass++; console.log('PASS ' + name); }
  else { fail++; console.log('FAIL ' + name + (extra ? ' :: ' + extra : '')); }
}
const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// 1. 빈 상태 -> SLOT3만 채우기 (031-B 재현 케이스)
{
  const { api, win, els, store } = boot(undefined);
  win.openPicker(2); win.pickChar('hiyuki');
  check('슬롯3만: party 고정길이3 [null,null,hiyuki]',
    eq(api.getParty(), [null, null, 'hiyuki']), JSON.stringify(api.getParty()));
  check('슬롯3만: 인원 1 / 3', els['party-count'].textContent === '1 / 3',
    els['party-count'].textContent);
  check('슬롯3만: 평균 T0 (3으로 나누지 않음)',
    els['party-tier'].textContent === '평균 T0', els['party-tier'].textContent);
  check('슬롯3만: 시너지 3인 메모 없음',
    !els['party-synergy'].innerHTML.includes('반주(아웃트로)'));
  check('슬롯3만: 저장값 [null,null,"hiyuki"]',
    store['wu_party'] === '[null,null,"hiyuki"]', store['wu_party']);
  check('슬롯3만: 슬롯 표시 SLOT 3 히유키',
    els['party-slots'].innerHTML.includes('SLOT 3') &&
    els['party-slots'].innerHTML.includes('히유키'));

  // 2. 이어서 SLOT1 채우기 -> 2명, 평균 실제 인원 기준
  win.openPicker(0); win.pickChar('jingran');
  check('슬롯1+3: party [jingran,null,hiyuki]',
    eq(api.getParty(), ['jingran', null, 'hiyuki']), JSON.stringify(api.getParty()));
  check('슬롯1+3: 인원 2 / 3', els['party-count'].textContent === '2 / 3',
    els['party-count'].textContent);
  check('슬롯1+3: 평균 T0', els['party-tier'].textContent === '평균 T0',
    els['party-tier'].textContent);
  check('슬롯1+3: 시너지 3인 메모 없음',
    !els['party-synergy'].innerHTML.includes('반주(아웃트로)'));

  // 3. SLOT1 삭제 -> SLOT3 멤버 당겨지지 않음
  win.removeSlot(0);
  check('삭제: party [null,null,hiyuki] 위치 보존',
    eq(api.getParty(), [null, null, 'hiyuki']), JSON.stringify(api.getParty()));
  check('삭제: 인원 1 / 3', els['party-count'].textContent === '1 / 3');
  check('삭제: 저장값 위치 보존', store['wu_party'] === '[null,null,"hiyuki"]',
    store['wu_party']);
}

// 4. 저장/재방문: 구멍 있는 기존 데이터 슬롯 위치 보존
{
  const { api, els } = boot([null, null, 'hiyuki']);
  check('재방문 구멍: [null,null,hiyuki] 유지',
    eq(api.getParty(), [null, null, 'hiyuki']), JSON.stringify(api.getParty()));
  check('재방문 구멍: 인원 1 / 3', els['party-count'].textContent === '1 / 3');
}
{
  const { api, els } = boot(['jingran', null, 'shorekeeper']);
  check('재방문 중간구멍: 위치 보존',
    eq(api.getParty(), ['jingran', null, 'shorekeeper']), JSON.stringify(api.getParty()));
  check('재방문 중간구멍: 인원 2 / 3', els['party-count'].textContent === '2 / 3');
}

// 5. 짧은 배열/잘못된 값 정규화
{
  const { api } = boot(['hiyuki']);
  check('짧은 배열: [hiyuki,null,null]',
    eq(api.getParty(), ['hiyuki', null, null]), JSON.stringify(api.getParty()));
}
{
  const { api } = boot([null, 'no-such-id', 'hiyuki', 'jingran']);
  check('무효 id 제거+3개 초과 절단, 위치 보존',
    eq(api.getParty(), [null, null, 'hiyuki']), JSON.stringify(api.getParty()));
}
{
  const { api } = boot(['hiyuki', 'hiyuki', null]);
  check('중복 제거: [hiyuki,null,null]',
    eq(api.getParty(), ['hiyuki', null, null]), JSON.stringify(api.getParty()));
}
{
  const { api, els } = boot('깨진값');
  check('비배열 저장값: 빈 파티', eq(api.getParty(), [null, null, null]));
  check('비배열 저장값: 인원 0 / 3', els['party-count'].textContent === '0 / 3');
}

// 6. 대조군 SLOT1->SLOT2 정상 + 3인 완성 시 시너지 메모
{
  const { api, win, els } = boot(undefined);
  win.openPicker(0); win.pickChar('hiyuki');
  win.openPicker(1); win.pickChar('jingran');
  check('대조군: [hiyuki,jingran,null]',
    eq(api.getParty(), ['hiyuki', 'jingran', null]), JSON.stringify(api.getParty()));
  check('대조군: 인원 2 / 3', els['party-count'].textContent === '2 / 3');
  win.openPicker(2); win.pickChar('shorekeeper');
  check('3인 완성: 인원 3 / 3', els['party-count'].textContent === '3 / 3');
  check('3인 완성: 시너지 메모 표시',
    els['party-synergy'].innerHTML.includes('메모'));
  win.clearParty();
  check('전체 비우기: [null,null,null]', eq(api.getParty(), [null, null, null]));
  check('전체 비우기: 인원 0 / 3', els['party-count'].textContent === '0 / 3');
}

console.log('\n' + pass + ' passed, ' + fail + ' failed');
process.exit(fail ? 1 : 0);
