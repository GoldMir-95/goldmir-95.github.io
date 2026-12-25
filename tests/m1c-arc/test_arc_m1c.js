// M1-C ARC Raiders: 비교 단위·우세·결측 / 공유 링크 / 가이드 프리셋 / 패치 기준 검증
// 사용법: node tests/m1c-arc/test_arc_m1c.js
'use strict';
const fs = require('fs');
const path = require('path');
const file = path.join(__dirname, '..', '..', 'site', 'extra', 'arc-raiders', 'index.html');
const html = fs.readFileSync(file, 'utf8');
let passed = 0, failed = 0;
function check(label, cond, detail) {
  if (cond) { passed++; console.log('PASS ' + label); }
  else { failed++; console.log('FAIL ' + label + (detail ? ' — ' + detail : '')); }
}

// 실제 데이터·함수 원문 추출 평가 (복사본 로직 아님)
const D = JSON.parse(html.match(/<script id="arc-data" type="application\/json">([\s\S]*?)<\/script>/)[1]);
const W = D.weapons, byName = Object.fromEntries(W.map(w => [w.n, w]));
function grab(re) { const m = html.match(re); if (!m) throw new Error('추출 실패: ' + re); return m[0]; }
const src = [
  grab(/var AMMO = \{[\s\S]*?\n  \};/),
  grab(/var AUGS = \[[\s\S]*?\n  \];/),
  grab(/var SHIELDS = \[[\s\S]*?\n  \];/),
  grab(/var QUICK = \[.*?\];/),
  'var MAPS = ' + JSON.stringify(D.maps) + ';',
  grab(/function rangeOf\(w\) \{[\s\S]*?\n  \}/),
  grab(/function numOf\(v\) \{.*\}/),
  grab(/function statBar\(v, max\) \{[\s\S]*?\n  \}/),
  grab(/function rangeText\(w\) \{[\s\S]*?\n  \}/),
  grab(/function dpsOf\(w\) \{[\s\S]*?\n  \}/),
  grab(/function magDmgOf\(w\) \{[\s\S]*?\n  \}/),
  grab(/function cmpCondField\(key\) \{.*\}/),
  grab(/function cmpWinner\(picked, key\) \{[\s\S]*?\n  \}/),
  grab(/function sanitizePlan\(p\) \{[\s\S]*?\n  \}/),
  grab(/var PRESETS = \{[\s\S]*?\n  \};/),
].join('\n');
const api = eval(src + '\n;({ AMMO, AUGS, SHIELDS, rangeText, statBar, cmpWinner, sanitizePlan, PRESETS })');

// --- 데이터 결측 현황 ---
check('무기 26 · ARC 26 · 맵 7', W.length === 26 && D.arc.length === 26 && D.maps.length === 7);
const noRange = W.filter(w => w.range == null).map(w => w.n).sort();
check('사거리 결측은 Dolabra뿐(123-A: Stiletto 51.8 위키 수치 반영)', JSON.stringify(noRange) === JSON.stringify(['Dolabra']), noRange.join(','));
check('결측 사거리는 수치 없음 명시(추정 없음)', api.rangeText(byName.Dolabra).includes('수치 없음') && !api.rangeText(byName.Dolabra).includes('추정'));
check('Stiletto 사거리 51.8m(ARC Raiders 위키 · 123-A)', api.rangeText(byName.Stiletto) === '51.8m', api.rangeText(byName.Stiletto));
check('정상 사거리는 m 단위', api.rangeText(byName.Kettle) === '42.8m');
check('결측 막대 숨김', api.statBar(null, 85) === '');
check('화면에 미확인 표기 없음', !html.includes('미확인'));

// --- 우세 판정 ---
check('1정만 담으면 우세 없음', api.cmpWinner([byName.Anvil], 'dmg') === null);
check('결측 섞이면 사거리 우세 없음', api.cmpWinner([byName.Dolabra, byName.Kettle], 'range') === null);
check('조건부 피해(Rascal 레이더 20) 섞이면 우세 없음', api.cmpWinner([byName.Rascal, byName.Ferro], 'dmg') === null);
check('조건부 연사(Dolabra ADS) 섞이면 DPS 우세 없음', api.cmpWinner([byName.Dolabra, byName.Tempest], 'dps') === null);
check('동률(Anvil·Ferro 피해 40)은 우세 없음', api.cmpWinner([byName.Anvil, byName.Ferro], 'dmg') === null);
const win = api.cmpWinner([byName.Tempest, byName.Kettle], 'rpm');
check('정상 우세+차이값(Tempest 연사 +100)', win && win.n === 'Tempest' && win.diff === 100, JSON.stringify(win));
check('비교 행 단위 라벨', ['피해 (1발)', '연사 (RPM)', '이론 DPS (피해/초)', '탄창 (발)', '사거리 (m)', '탄약 무게'].every(t => html.includes(t)));
check('우세 각주(결측·조건부 판정 제외)', html.includes('우세를 판정하지 않습니다'));

// --- 공유 링크 ---
const clean = api.sanitizePlan({ aug: 'loot1', shield: 'light', w1: 'Ferro', w2: 'Stitcher', ammo: 120, q: ['밴디지'], map: 'Dam Battlegrounds', user: 'someone', id: 123, savedAt: 1 });
check('공유 세팅은 화이트리스트 필드만', clean && JSON.stringify(Object.keys(clean).sort()) === JSON.stringify(['ammo', 'aug', 'map', 'q', 'shield', 'w1', 'w2']), JSON.stringify(clean));
check('잘못된 공유 세팅 거부', api.sanitizePlan({ aug: 'x', shield: 'light', w1: 'Ferro', w2: 'Stitcher', map: 'Dam Battlegrounds' }) === null);
check('공유 수신 시 개인 저장 덮어쓰기 금지', html.includes('applyPlan(p, true)') && html.includes('내 저장값은 그대로예요'));
check('공유 복사 실패 폴백(주소창 링크)', html.includes('주소창 링크를 직접 복사하세요'));

// --- 가이드 프리셋: 전부 기존 데이터·호환·스택 단위 ---
for (const [key, p] of Object.entries(api.PRESETS)) {
  const aug = api.AUGS.find(a => a.id === p.aug);
  const w1 = byName[p.w1];
  check(`프리셋 ${key}: 무기·방패 호환·탄약 스택 단위`,
    !!aug && !!w1 && !!byName[p.w2] && aug.shields.includes(p.shield) && p.ammo % api.AMMO[w1.ammo].stack === 0,
    JSON.stringify(p));
}
check('가이드 첫 판·무자본 카드', html.includes('첫 판 · 초보') && html.includes('무자본 · 프리 로드아웃') && html.includes("applyPreset('free')"));
check('가이드 카드 탄약 명시', ['탄약 120발', '탄약 100발', '탄약 60발', '탄약 160발', '탄약 24발'].every(t => html.includes(t)));

// --- 패치 기준 ---
check('기준 2.11.0 · 2026-12-22 표기', html.includes('2.11.0 기준') && html.includes('2026-12-22'));
check('낡은 2.10.0 기준 표기 없음', !html.includes('2.10.0 기준'));
check('2.11.0 수치 변경 없음 명시', html.includes('무기·ARC 수치 변경이 없습니다'));
check('크로스플레이 시범 종료 반영', html.includes('시범 종료(2.11.0'));

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
