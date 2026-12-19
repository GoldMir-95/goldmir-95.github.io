// 모달 뒤로가기 회귀 테스트 — 허브 파일에서 실제 모달/탭 코드를 추출해
// 히스토리·DOM 스텁으로 실행합니다. (실기기 제스처/BFCache는 미검증)
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ARC = process.env.ARC_HTML || path.join(__dirname, '../../../site/extra/arc-raiders/index.html');
const SP = process.env.SP_HTML || path.join(__dirname, '../../../site/extra/silver-palace/index.html');

let passed = 0, failed = 0;
function ok(cond, name) {
  if (cond) { passed++; console.log('PASS ' + name); }
  else { failed++; console.log('FAIL ' + name); }
}
function el() {
  const cls = new Set();
  return {
    classList: {
      add: c => cls.add(c), remove: c => cls.delete(c),
      contains: c => cls.has(c),
      toggle: (c, on) => { if (on) cls.add(c); else cls.delete(c); }
    },
    dataset: {}, style: {}, value: '', hidden: false,
    setAttribute() {}, scrollIntoView() {}, focus() {}
  };
}
function makeEnv(ids, hash) {
  const els = {};
  ids.forEach(id => { els[id] = el(); });
  const listeners = {};
  const location = { hash: hash || '', search: '', href: 'https://example.test/hub/' + (hash || '') };
  const history = {
    pushCount: 0, replaceCount: 0, backCount: 0, state: null,
    pushState(state, _t, url) { this.pushCount++; this.state = state; if (url) location.href = url; },
    replaceState(state, _t, url) { this.replaceCount++; this.state = state; if (url) { location.href = url; const i = url.indexOf('#'); location.hash = i >= 0 ? url.slice(i) : ''; } },
    back() { this.backCount++; }
  };
  const sandbox = {
    console, setTimeout: () => 0,
    document: {
      getElementById: id => els[id] || (els[id] = el()),
      querySelectorAll: () => [],
      body: el()
    },
    window: { addEventListener: (type, fn) => { listeners[type] = fn; } },
    history, location,
    currentQuery: '', ROSTER: [{ name: '탐정' }, { name: '렉스' }],
    renderCharModal: () => {}
  };
  sandbox.globalThis = sandbox;
  vm.createContext(sandbox);
  return { sandbox, els, listeners, history, location };
}
function block(html, start, end) {
  const i = html.indexOf(start), j = html.indexOf(end, i);
  if (i < 0 || j < 0) { console.log('FAIL 추출 구간 없음(수정 전 코드): ' + start); process.exit(1); }
  return html.slice(i, j + end.length);
}

/* ---------------- ARC Raiders ---------------- */
{
  const html = fs.readFileSync(ARC, 'utf8');
  const code = block(html, '/* modal-history:start', '/* modal-history:end */');
  const env = makeEnv(['modal'], '#tab-weapons');
  vm.runInContext(code + '\n;globalThis.__api = { noteModalOpen, closeModal };', env.sandbox);
  const api = env.sandbox.__api;
  const modal = env.els['modal'];

  modal.classList.add('open'); env.sandbox.document.body.style.overflow = 'hidden';
  api.noteModalOpen();
  ok(env.history.pushCount === 1 && env.history.state.nexaModal === 'arc-detail', 'ARC 모달 열면 히스토리 1개 push');
  api.noteModalOpen();
  ok(env.history.pushCount === 1, 'ARC 중복 열기 push 없음');
  env.listeners['popstate']();
  ok(!modal.classList.contains('open') && env.history.backCount === 0, 'ARC 뒤로가기(popstate)는 모달만 닫음');
  ok(env.sandbox.document.body.style.overflow === '', 'ARC 뒤로가기 후 스크롤 잠금 해제');

  modal.classList.add('open'); api.noteModalOpen();
  api.closeModal();
  ok(!modal.classList.contains('open') && env.history.backCount === 1, 'ARC 닫기 버튼/ESC는 히스토리 항목 소비(back 1회)');
  env.listeners['popstate']();
  ok(env.history.backCount === 1, 'ARC 닫은 뒤 popstate는 무동작');
  api.closeModal();
  ok(env.history.backCount === 1, 'ARC 닫힌 모달 closeModal은 back 없음');
}

/* ---------------- Silver Palace: 모달 ---------------- */
{
  const html = fs.readFileSync(SP, 'utf8');
  const modalCode = block(html, '/* modal-history:start', '/* modal-history:end */');
  const openVersion = block(html, 'function openVersionModal()', 'noteModalOpen("version-modal"); }');
  const openChar = block(html, 'function openCharModal(name) {', 'noteModalOpen("char-modal");\n}');
  const env = makeEnv(['version-modal', 'report-modal', 'char-modal'], '#tab-roster');
  const prelude = 'let charModalName = "";\n';
  vm.runInContext(prelude + modalCode + '\n' + openVersion + '\n' + openChar +
    '\n;globalThis.__api = { closeModal, openVersionModal, openCharModal };', env.sandbox);
  const api = env.sandbox.__api;

  api.openVersionModal();
  ok(env.els['version-modal'].classList.contains('open') && env.history.pushCount === 1, 'SP 버전 모달 열면 push 1회');
  env.listeners['popstate']();
  ok(!env.els['version-modal'].classList.contains('open') && env.history.backCount === 0, 'SP 뒤로가기는 모달만 닫음');

  api.openCharModal('탐정');
  api.openCharModal('렉스');
  ok(env.history.pushCount === 2, 'SP 캐릭터 모달 갈아타기 중복 push 없음');
  api.closeModal('char-modal');
  ok(env.history.backCount === 1, 'SP 닫기 버튼은 히스토리 항목 소비(back 1회)');

  api.openCharModal('탐정');
  api.openVersionModal(); // 다른 모달로 교체
  ok(env.history.pushCount === 3 && env.history.replaceCount >= 1, 'SP 모달 교체는 push 대신 replace');
  // ESC 핸들러와 같은 순서로 전부 닫기
  api.closeModal('version-modal'); api.closeModal('report-modal'); api.closeModal('char-modal');
  ok(env.history.backCount === 2, 'SP ESC 전체 닫기는 back 정확히 1회 추가');
  api.closeModal('char-modal');
  ok(env.history.backCount === 2, 'SP 닫힌 모달 closeModal은 back 없음');
}

/* ---------------- Silver Palace: 탭 해시 ---------------- */
{
  const html = fs.readFileSync(SP, 'utf8');
  const tabCode = block(html, 'function switchTab(tab', 'if (target && document.getElementById("tab-" + target)) switchTab(target, true);\n}');
  const env = makeEnv(['tools', 'tab-roster', 'tab-combat', 'tab-cipher'], '');
  vm.runInContext('let currentTab = "search";\n' + tabCode +
    '\n;globalThis.__api = { switchTab, goTab, openTabFromLocation, getTab: () => currentTab };', env.sandbox);
  const api = env.sandbox.__api;

  api.switchTab('combat');
  ok(env.location.hash === '#tab-combat' && api.getTab() === 'combat', 'SP 탭 전환이 해시에 반영');
  env.location.hash = '#tab-combat&party=abc';
  api.switchTab('roster');
  ok(env.location.hash === '#tab-roster&party=abc', 'SP 탭 전환 시 파티 공유 해시 보존');
  env.location.hash = '#tab-cipher&party=xyz';
  api.openTabFromLocation();
  ok(api.getTab() === 'cipher' && env.location.hash === '#tab-cipher&party=xyz', 'SP 해시에서 탭 복원(파티 해시 유지)');
  env.location.hash = '#party=xyz';
  api.openTabFromLocation();
  ok(api.getTab() === 'cipher', 'SP 파티 해시만으로는 탭 변경 없음');
}

console.log('\n' + passed + ' passed, ' + failed + ' failed');
process.exit(failed ? 1 : 0);
