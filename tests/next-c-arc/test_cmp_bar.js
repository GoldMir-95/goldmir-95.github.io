// next-C ARC Raiders: 비교 고정 바 (트레이 화면 밖일 때만 표시 · 44px · 이동)
// 사용법: node tests/next-c-arc/test_cmp_bar.js
'use strict';
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', '..', 'site', 'extra', 'arc-raiders', 'index.html'), 'utf8');
let passed = 0, failed = 0;
function check(label, cond, detail) {
  if (cond) { passed++; console.log('PASS ' + label); }
  else { failed++; console.log('FAIL ' + label + (detail ? ' — ' + detail : '')); }
}

// --- 정적 구조 ---
check('고정 바 마크업·초기 hidden', /id="cmp-bar"[^>]*hidden/.test(html) && html.includes('id="cmp-bar-names"'));
check('비교 보기 버튼이 goCmpTray 호출', html.includes('onclick="goCmpTray()"'));
check('버튼 44px·safe-area·고정 위치', /\.cmp-bar button \{[^}]*min-height: 44px; min-width: 44px/.test(html)
  && html.includes('env(safe-area-inset-bottom') && /\.cmp-bar \{[^}]*position: fixed/.test(html));
check('바가 가리지 않게 하단 여백 확보', html.includes('body.cmp-bar-on #view-weapons { padding-bottom: 88px; }'));
check('트레이 포커스 이동 대상(tabindex -1)', html.includes('id="cmp-tray" tabindex="-1"'));
check('IntersectionObserver로 트레이 가시성 추적', html.includes('new IntersectionObserver') && html.includes('cmpTrayVisible = !!(es[0] && es[0].isIntersecting)'));
check('goCmpTray 전역 노출', html.includes('window.goCmpTray = goCmpTray'));
check('모션 감소 시 즉시 이동', html.includes("prefers-reduced-motion: reduce"));

// --- 실제 함수 추출 평가 (복사본 로직 아님) ---
function grab(re) { const m = html.match(re); if (!m) throw new Error('추출 실패: ' + re); return m[0]; }
const bar = { hidden: true }, names = { innerHTML: '' };
const classes = new Set();
const tray = { scrolled: null, focused: null,
  scrollIntoView(o) { this.scrolled = o; }, focus(o) { this.focused = o; } };
global.document = {
  getElementById: id => ({ 'cmp-bar': bar, 'cmp-bar-names': names, 'cmp-tray': tray }[id] || null),
  body: { classList: { toggle: (c, on) => { on ? classes.add(c) : classes.delete(c); } } },
};
global.window = { matchMedia: () => ({ matches: false }) };
const src = [
  'var state = { cmp: ["Kettle", "없는무기", "Anvil"] };',
  'var W = [{ n: "Kettle", ko: "케틀" }, { n: "Anvil", ko: "앤빌" }];',
  'function esc(s) { return String(s); }',
  'function wLabel(w) { return w.ko || w.n; }',
  grab(/var cmpTrayVisible = .*;/),
  grab(/function pickedWeapons\(\) \{[\s\S]*?\n  \}/),
  grab(/function renderCmpBar\(picked\) \{[\s\S]*?\n  \}/),
  grab(/function goCmpTray\(\) \{[\s\S]*?\n  \}/),
].join('\n');
const api = eval(src + '\n;({ pickedWeapons, renderCmpBar, goCmpTray, setVisible: v => { cmpTrayVisible = v; } })');

const picked = api.pickedWeapons();
check('없는 무기 걸러 담은 무기만', picked.length === 2 && picked[0].n === 'Kettle' && picked[1].n === 'Anvil');
api.setVisible(true); api.renderCmpBar(picked);
check('트레이 보이면 바 숨김', bar.hidden === true);
check('이름·개수 표시', names.innerHTML.includes('비교 2/3') && names.innerHTML.includes('케틀 · 앤빌'), names.innerHTML);
check('담은 무기 있으면 하단 여백 클래스', classes.has('cmp-bar-on'));
api.setVisible(false); api.renderCmpBar(picked);
check('트레이 안 보이면 바 표시', bar.hidden === false);
api.renderCmpBar([]);
check('비우면 바 숨김·여백 해제', bar.hidden === true && !classes.has('cmp-bar-on'));
api.goCmpTray();
check('비교 보기는 트레이로 스크롤+포커스', tray.scrolled && tray.scrolled.block === 'start'
  && tray.focused && tray.focused.preventScroll === true, JSON.stringify(tray.scrolled));

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
