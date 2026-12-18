'use strict';
/* NEXA 033-B STS2 빌더 통계 테스트.
   실제 index.html의 내장 데이터와 인라인 스크립트를 Node vm에서 실행하고,
   빌더 클릭 핸들러로 카드를 담아 렌더링된 통계·경고를 검증한다.
   중복 수량은 UI 토글로 만들 수 없어 실제 builderStats 함수 원문을 추출해 검증한다. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname,'..','..','..','site','extra','sts2','index.html'), 'utf8');
const dataJson = html.match(/<script id="st-data"[^>]*>([\s\S]*?)<\/script>/)[1];
const mainScript = html.match(/<script>\n([\s\S]*?)\n<\/script>/)[1];
const DATA = JSON.parse(dataJson);

function loadApp() {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) {
      elements.set(id, {
        id, innerHTML: '', textContent: id === 'st-data' ? dataJson : '',
        hidden: false, style: {}, onclick: null,
        setAttribute() {}, getAttribute() { return null; },
      });
    }
    return elements.get(id);
  }
  const sandbox = {
    console,
    document: {
      getElementById: element,
      documentElement: { getAttribute: () => 'dark', setAttribute() {} },
    },
    localStorage: { getItem: () => null, setItem() {} },
    location: { hash: '' },
    history: { replaceState() {} },
  };
  sandbox.window = sandbox;
  sandbox.addEventListener = () => {};
  vm.createContext(sandbox);
  vm.runInContext(mainScript, sandbox);
  return { elements, element };
}

function click(element, attrValue) {
  assert.equal(typeof element.onclick, 'function', '클릭 핸들러가 있어야 한다');
  element.onclick({ target: { closest: () => ({ getAttribute: () => attrValue }) } });
}
function pick(app, name) { click(app.element('builder'), name); }
function selectBuildChar(app, id) { click(app.element('arch-chips'), id); }

/* 렌더링된 통계 행에서 <b>값</b>라벨 쌍을 읽는다. */
function stats(app) {
  const out = {};
  const re = /<b>([^<]*)<\/b>([^<]*)/g;
  let m;
  const box = app.element('builder').innerHTML;
  while ((m = re.exec(box)) !== null) out[m[2].trim()] = m[1].trim();
  return out;
}
function warnText(app) {
  const m = app.element('builder').innerHTML.match(/<p class="st-warn">([^<]*)<\/p>/);
  return m ? m[1] : '';
}

let passed = 0;
function check(name, fn) {
  fn();
  passed++;
  console.log('ok - ' + name);
}

/* 01+02+03: 0코스트·X·미확인·고정 분리, 유형 합=전체, 단정 경고 보류 */
check('0/X/미확인/고정 분리 + 유형 미확인 별도 집계 + 경고 보류', () => {
  const app = loadApp();
  selectBuildChar(app, 'regent');
  pick(app, 'Falling Star'); // 0, Attack
  pick(app, 'Stardust');     // X, Attack
  pick(app, 'Guiding Star'); // 데이터 없음: 비용·유형 미확인
  pick(app, 'Venerate');     // 1, Skill
  const s = stats(app);
  assert.equal(s['담은 카드'], '4');
  assert.equal(s['평균 코스트 (계산대상 2/4)'], '0.5', '0 포함, X·누락 제외 평균');
  assert.equal(s['X 코스트'], '1');
  assert.equal(s['비용 미확인'], '1');
  assert.equal(s['공격'], '2');
  assert.equal(s['스킬'], '1', '미확인을 스킬로 세면 안 된다');
  assert.equal(s['파워'], '0');
  assert.equal(s['유형 미확인'], '1');
  assert.equal(2 + 1 + 0 + 1, 4, '유형 합 = 전체');
  const w = warnText(app);
  assert.ok(!w.includes('한 장도 없습니다'), '유형 미확인 시 파워 없음 단정 금지: ' + w);
  assert.ok(w.includes('미확인'), '보류 사유를 밝혀야 한다: ' + w);
});

/* 01: 계산 대상 없음은 0.0이 아니라 — */
check('숫자 비용 대상 없음은 평균 — 표시', () => {
  const app = loadApp();
  selectBuildChar(app, 'regent');
  pick(app, 'Stardust');     // X
  pick(app, 'Guiding Star'); // 미확인
  const s = stats(app);
  assert.equal(s['평균 코스트 (계산대상 0/2)'], '—');
  assert.equal(s['X 코스트'], '1');
  assert.equal(s['비용 미확인'], '1');
  assert.equal(s['유형 미확인'], '1');
});

/* 01 대조군: 0코스트만 있으면 평균 0.0이 정당하다 */
check('0코스트만 담은 덱은 평균 0.0 (대상 있음)', () => {
  const app = loadApp();
  selectBuildChar(app, 'regent');
  pick(app, 'Falling Star'); // 0 Attack
  pick(app, 'Alignment');    // 0 Skill
  pick(app, 'Comet');        // 0 Attack
  const s = stats(app);
  assert.equal(s['평균 코스트 (계산대상 3/3)'], '0.0');
  assert.equal(s['X 코스트'], '0');
  assert.equal(s['비용 미확인'], '0');
  assert.equal(s['유형 미확인'], '0');
});

/* 03 대조군: 전부 확인된 덱의 파워 없음 경고는 유지 */
check('정상 덱(전부 확인) 파워 없음 경고 유지', () => {
  const app = loadApp(); // ironclad 기본
  pick(app, 'Dominate');  // 1 Skill
  pick(app, 'Fiend Fire'); // 2 Attack
  pick(app, 'Body Slam'); // 1 Attack
  pick(app, 'Bash');      // 2 Attack
  const s = stats(app);
  assert.equal(s['평균 코스트 (계산대상 4/4)'], '1.5');
  assert.equal(s['파워'], '0');
  assert.equal(s['유형 미확인'], '0');
  assert.ok(warnText(app).includes('파워(Power)가 한 장도 없습니다'), warnText(app));
});

/* 03 대조군: 파워가 있으면 좋은 덱 안내 유지 */
check('파워 포함 정상 덱 안내 유지', () => {
  const app = loadApp();
  pick(app, 'Dominate');
  pick(app, 'Fiend Fire');
  pick(app, 'Body Slam');
  pick(app, 'Inflame'); // 1 Power
  const s = stats(app);
  assert.equal(s['파워'], '1');
  assert.ok(warnText(app).includes('좋습니다'), warnText(app));
});

/* 02: 중복 수량 반영 — 실제 builderStats 원문 추출 실행 */
check('중복 수량이 비용·유형 집계에 반영', () => {
  const start = html.indexOf('function builderStats');
  assert.ok(start >= 0, 'builderStats 함수가 있어야 한다');
  const end = html.indexOf('\n  function renderBuilder', start);
  assert.ok(end > start, 'builderStats 범위를 찾을 수 있어야 한다');
  const src = html.slice(start, end);
  const chars = DATA.chars.concat(DATA.fool ? [DATA.fool] : []);
  const cardByName = (charId, name) => {
    const c = chars.find((x) => x.id === charId);
    return c ? (c.cards.find((x) => x.n === name) || null) : null;
  };
  const builderStats = new Function('cardByName', src + '\nreturn builderStats;')(cardByName);
  const s = builderStats('regent', ['Falling Star', 'Falling Star', 'Stardust', 'Guiding Star', 'Guiding Star']);
  assert.equal(s.total, 5);
  assert.equal(s.avg, '0.0');
  assert.equal(s.costCount, 2);
  assert.equal(s.xCount, 1);
  assert.equal(s.unknownCost, 2);
  assert.equal(s.atk, 3);
  assert.equal(s.skl, 0);
  assert.equal(s.pow, 0);
  assert.equal(s.unknownType, 2);
  assert.equal(s.atk + s.skl + s.pow + s.unknownType, s.total);
  const none = builderStats('regent', ['Stardust', 'Guiding Star']);
  assert.equal(none.avg, '—');
  assert.equal(none.costCount, 0);
});

console.log('\n' + passed + ' passed');
