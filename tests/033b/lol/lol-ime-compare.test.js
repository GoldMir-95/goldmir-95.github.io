'use strict';
/*
 * NEXA 033-B D (과제 10·11·12) 합성 이벤트 테스트.
 *
 * 실제 index.html의 인라인 스크립트와 lol-data JSON을 그대로 불러와,
 * 페이지가 window에 내보낸 실제 핸들러(onChampKey/onAugKey/onAugInput 등)에
 * 합성 키 이벤트를 넣는다. 핸들러 로직을 복제하지 않는다.
 *
 * 주의: 이것은 합성 이벤트 검증이다. 실제 기기·브라우저 IME에서
 * compositionstart/update/end와 keydown이 어떤 순서로 오는지, keyCode 229가
 * 실제로 찍히는지는 이 테스트로 확인할 수 없으며 실기기 확인이 별도로 필요하다.
 */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname,'..','..','..','site','extra','lol','index.html'), 'utf8');
const dataJson = /<script id="lol-data" type="application\/json">([\s\S]*?)<\/script>/.exec(html)[1];
const mainScript = /<script>\n(\(function \(\) \{[\s\S]*?\n\}\)\(\);\n)<\/script>/.exec(html)[1];

function decodeEntities(s) {
  return s.replace(/&quot;/g, '"').replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
}

class El {
  constructor(id) {
    this.id = id || '';
    this.children = [];
    this.dataset = {};
    this.style = {};
    this.attrs = {};
    this.className = '';
    this.textContent = '';
    this.value = '';
    this.hidden = false;
    this.focused = false;
    this._innerHTML = '';
    const classes = new Set();
    this.classList = {
      add: (c) => classes.add(c),
      remove: (c) => classes.delete(c),
      contains: (c) => classes.has(c),
      toggle: (c, force) => { if (force) classes.add(c); else classes.delete(c); },
    };
  }
  set innerHTML(v) { this._innerHTML = String(v); }
  get innerHTML() { return this._innerHTML; }
  setAttribute(k, v) { this.attrs[k] = String(v); }
  getAttribute(k) { return k in this.attrs ? this.attrs[k] : null; }
  removeAttribute(k) { delete this.attrs[k]; }
  addEventListener() {}
  removeEventListener() {}
  appendChild(c) { this.children.push(c); return c; }
  removeChild(c) { this.children = this.children.filter((x) => x !== c); return c; }
  insertBefore(c) { this.children.unshift(c); return c; }
  remove() {}
  focus() { this.focused = true; }
  blur() { this.focused = false; }
  scrollIntoView() {}
  contains() { return false; }
  querySelector() { return null; }
  querySelectorAll(selector) {
    // 렌더된 innerHTML에서 실제 버튼 속성을 읽어 항목을 만든다.
    const attr = /\[([a-z-]+)\]/.exec(selector);
    if (!attr) return [];
    const re = new RegExp(attr[1] + '="([^"]*)"', 'g');
    const out = [];
    let m;
    while ((m = re.exec(this._innerHTML)) !== null) {
      const el = new El('');
      el.attrs[attr[1]] = decodeEntities(m[1]);
      const slot = /data-slot="([^"]*)"/.exec(this._innerHTML.slice(m.index, m.index + 200));
      if (slot) el.attrs['data-slot'] = slot[1];
      out.push(el);
    }
    return out;
  }
}

function loadPage() {
  const elements = new Map();
  const getEl = (id) => {
    if (!elements.has(id)) elements.set(id, new El(id));
    return elements.get(id);
  };
  getEl('lol-data').textContent = dataJson;
  const document = {
    getElementById: getEl,
    createElement: () => new El(''),
    querySelector: () => null,
    querySelectorAll: () => [],
    addEventListener: () => {},
    documentElement: new El('html'),
    body: new El('body'),
  };
  const sandbox = {
    console,
    document,
    localStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
    location: { hash: '', href: 'https://example.invalid/ko/lol/' },
    history: { replaceState: () => {} },
    navigator: {},
    setTimeout,
    clearTimeout,
  };
  sandbox.window = sandbox;
  sandbox.addEventListener = () => {};
  vm.createContext(sandbox);
  vm.runInContext(mainScript, sandbox, { filename: 'lol/index.html#inline-script' });
  return { window: sandbox, el: getEl };
}

function keyEvent(key, extra) {
  return Object.assign({
    key,
    isComposing: false,
    keyCode: key === 'Enter' ? 13 : 0,
    which: key === 'Enter' ? 13 : 0,
    defaultPrevented: false,
    preventDefault() { this.defaultPrevented = true; },
  }, extra || {});
}
const composing = (key) => keyEvent(key, { isComposing: true, keyCode: 229, which: 229 });
const keyCode229Only = (key) => keyEvent(key, { isComposing: false, keyCode: 229, which: 229 });

let passed = 0;
function check(name, fn) {
  fn();
  passed += 1;
  console.log('ok - ' + name);
}

const { window: W, el } = loadPage();
assert.equal(typeof W.onChampKey, 'function', '실제 onChampKey 핸들러가 내보내져야 함');
assert.equal(typeof W.onAugKey, 'function', '실제 onAugKey 핸들러가 내보내져야 함');
assert.equal(typeof W.onAugInput, 'function', '실제 onAugInput 핸들러가 내보내져야 함');

/* ---- 과제 11: 챔피언 검색 한글 조합 ---- */
check('11: 조합 중 방향키는 챔피언 활성 항목을 움직이지 않는다', () => {
  el('champ-q').value = '';
  W.onChampFocus(); // 활성 항목 0번
  W.onChampKey(composing('ArrowDown'));
  W.onChampKey(keyCode229Only('ArrowDown'));
  // 활성 항목이 그대로 0번이면 목록 첫 항목(애쉬)에 is-active가 남는다.
  assert.match(el('champ-list').innerHTML, /combo-item is-active"[^>]*data-champ-opt="Ashe"/);
});

check('11: 조합 중 Enter는 챔피언을 선택하지 않는다', () => {
  W.onChampKey(composing('Enter'));
  W.onChampKey(keyCode229Only('Enter'));
  assert.equal(el('pick-name').textContent, '챔피언을 먼저 고르세요');
});

check('11: 일반 방향키+Enter는 기존대로 챔피언을 선택한다', () => {
  W.onChampKey(keyEvent('ArrowDown')); // 0번 -> 1번(아리)
  assert.match(el('champ-list').innerHTML, /combo-item is-active"[^>]*data-champ-opt="Ahri"/);
  W.onChampKey(keyEvent('ArrowUp')); // 다시 0번(애쉬)
  W.onChampKey(keyEvent('Enter'));
  assert.match(el('pick-name').textContent, /^애쉬 · /);
});

/* ---- 과제 12: 증강 입력 한글 조합 ---- */
function pickAugByTyping(slot, name) {
  el('aug-q-' + slot).value = name;
  W.onAugInput(slot, name);
  W.onAugKey(keyEvent('Enter'), slot);
}

check('12: 조합 중 Enter·방향키는 증강을 선택·이동하지 않는다', () => {
  el('aug-q-0').value = '보석 건틀릿';
  W.onAugInput(0, '보석 건틀릿');
  el('aug-q-1').focused = false;
  W.onAugKey(composing('ArrowDown'), 0);
  W.onAugKey(composing('Enter'), 0);
  W.onAugKey(keyCode229Only('Enter'), 0);
  // 선택됐다면 다음 칸으로 포커스가 이동하고 비교 안내가 2칸 부족으로 바뀐다.
  assert.equal(el('aug-q-1').focused, false);
  assert.match(el('cmp-help').textContent, /3칸이 비어 있습니다/);
});

check('12: 일반 Enter는 기존대로 증강을 선택한다', () => {
  W.onAugKey(keyEvent('Enter'), 0); // 보석 건틀릿
  assert.match(el('cmp-help').textContent, /2칸이 비어 있습니다/);
});

/* ---- 과제 10: 이름 수정 무효 시 배지·비교 결과 재계산/해제 ---- */
check('10: 3칸을 채우면 동률 1순위 배지와 비교 결과가 나온다', () => {
  pickAugByTyping(1, '양손잡이'); // 애쉬 96점, 보석 건틀릿과 동률
  pickAugByTyping(2, '지옥의 전도체'); // 92점
  assert.equal(el('best').hidden, false);
  assert.equal(el('best-name').textContent, '보석 건틀릿 · 양손잡이 (동률)');
  assert.equal(el('slot-rank-0').textContent, '동률 1순위');
  assert.equal(el('slot-rank-1').textContent, '동률 1순위');
  assert.equal(el('slot-rank-2').textContent, '');
});

check('10: 증강 이름을 고쳐 무효가 되면 배지가 모두 해제되고 결과가 숨는다', () => {
  el('aug-q-0').value = '보석 건틀릿x';
  W.onAugInput(0, '보석 건틀릿x');
  assert.equal(el('slot-rank-0').textContent, '');
  assert.equal(el('slot-rank-1').textContent, '', '다른 칸의 1순위 배지도 남으면 안 됨');
  assert.equal(el('slot-rank-2').textContent, '');
  assert.equal(el('slot-rank-1').className, 'slot-rank');
  assert.equal(el('best').hidden, true);
  assert.equal(el('cmp-help').hidden, false);
  assert.match(el('cmp-help').textContent, /1칸이 비어 있습니다/);
});

check('10: 다시 고르면 비교 결과와 배지가 재계산된다', () => {
  pickAugByTyping(0, '민병대'); // 애쉬 88점 -> 양손잡이 단독 1순위
  assert.equal(el('best').hidden, false);
  assert.equal(el('best-name').textContent, '양손잡이');
  assert.equal(el('slot-rank-0').textContent, '');
  assert.equal(el('slot-rank-1').textContent, '1순위');
  assert.equal(el('slot-rank-2').textContent, '');
});

check('10: 이름을 비워 무효가 돼도 배지가 해제된다', () => {
  el('aug-q-1').value = '';
  W.onAugInput(1, '');
  assert.equal(el('slot-rank-0').textContent, '');
  assert.equal(el('slot-rank-1').textContent, '');
  assert.equal(el('slot-rank-2').textContent, '');
  assert.equal(el('best').hidden, true);
  assert.match(el('cmp-help').textContent, /1칸이 비어 있습니다/);
});

console.log('\n' + passed + '개 합성 이벤트 테스트 통과');
console.log('주의: 합성 이벤트 검증이며, 실제 기기 IME의 이벤트 순서·229 발생은 실기기 확인이 별도로 필요하다.');
